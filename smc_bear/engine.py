"""Módulo de señales: combina dirección H4, evento habilitante y confirmación M15.

Flujo por cada vela M15 cerrada (instante t = close_time):
  A) el bróker simulado procesa la vela (rellenos y SL/TP de órdenes previas);
  B) se incorporan las velas H4 cerradas en o antes de t y se actualiza H4;
  C) se evalúa el evento habilitante (en H4 o M15, según configuración) solo si H4 está READY;
  D) M15 busca confirmación bajista solo en velas que abren en o después del evento;
  E) se actualiza la estructura M15 y se devuelve el SignalState.
Nunca se generan señales alcistas: M15 no puede cambiar la dirección de H4.
"""
from __future__ import annotations

from bisect import bisect_left
from dataclasses import dataclass, field, asdict
from datetime import datetime

from .broker import SimBroker
from .config import get, required_components, validate_or_raise
from .data import DataError, IncrementalH4Resampler
from .events import EventTracker
from .h4 import H4Analyzer
from .journal import Alerts, Journal
from .models import Candle, iso
from .swings import Swing, SwingDetector


@dataclass
class SignalState:
    time: str                       # cierre de la vela M15 evaluada
    bar_open_time: str
    h4_status: str                  # READY | NOT_READY | INVALIDATED | CONSUMED
    h4_trend: str
    h4_setup_id: int | None
    h4_missing: list[str]
    h4_event: dict | None           # último evento habilitante detectado (si hay)
    h4_events_done: list[dict]
    h4_next_event: str | None
    m15_status: str                 # DISABLED | WAITING_NEXT_BAR | SEARCHING | SIGNALLED
    action: str                     # WAIT | ENTRY_SIGNAL
    reason_code: str
    reason: str
    timestamps: dict = field(default_factory=dict)
    signal: dict | None = None

    def to_dict(self) -> dict:
        return asdict(self)


class SignalEngine:
    def __init__(self, cfg: dict, h4_bars: list[Candle] | None = None, journal: Journal | None = None,
                 alerts: Alerts | None = None, broker: SimBroker | None = None,
                 signal_log_mode: str = "changes"):
        validate_or_raise(cfg)
        self.cfg = cfg
        self.required = required_components(cfg)
        self.h4a = H4Analyzer(cfg)
        self.ecfg = cfg["h4"]["enabling_events"]
        self.mcfg = cfg["m15"]
        self.journal = journal or Journal(None)
        self.alerts = alerts or Alerts()
        self.broker = broker or SimBroker(cfg)
        self.signal_log_mode = signal_log_mode
        if get(cfg, "data.h4_source") == "resample":
            self.resampler = IncrementalH4Resampler(get(cfg, "data.h4_resample_offset_minutes"))
            self._h4_ext = None
        else:
            if h4_bars is None:
                raise ValueError("data.h4_source='file' requiere velas H4")
            self.resampler = None
            self._h4_ext = list(h4_bars)
        self._h4_ptr = 0
        self.m15_sd = SwingDetector(self.mcfg["swing_left"], self.mcfg["swing_right"], self.mcfg["tie_rule"])
        self.m15_bars: list[Candle] = []
        self._open_times: list[datetime] = []
        self._active_lows: list[Swing] = []
        self.tracker: EventTracker | None = None
        self.window: dict | None = None
        self._signal_seq = 1
        self._last_key = None
        self._bar_discards: list[dict] = []

    # ================================================================ API
    def on_m15_bar(self, bar: Candle) -> SignalState:
        if self.m15_bars and bar.open_time <= self.m15_bars[-1].open_time:
            raise DataError(f"Vela M15 fuera de orden: {iso(bar.open_time)}")
        t = bar.close_time
        self._bar_discards = []

        # A) bróker simulado
        for ev in self.broker.on_bar(bar):
            self._order_event(ev)

        self.m15_bars.append(bar)
        self._open_times.append(bar.open_time)
        idx = len(self.m15_bars) - 1

        # B) H4 cerradas
        if self.resampler is not None:
            self.resampler.on_m15(bar)
        src = self.resampler.ready if self.resampler is not None else self._h4_ext
        while self._h4_ptr < len(src) and src[self._h4_ptr].close_time <= t:
            h = src[self._h4_ptr]
            self._h4_ptr += 1
            for log in self.h4a.on_bar(h):
                self.journal.write("h4", log)
                if log["code"] in ("H4_SETUP_CREADO", "H4_SETUP_INVALIDADO", "H4_IDM_DETECTADO"):
                    self.alerts.emit(log["code"], log["time"], log["detail"])
            self._sync_setup(h.close_time)
            if self.ecfg["timeframe"] == "H4":
                self._check_event(h, "H4")
        self._sync_setup(t)

        # C) evento en M15
        if self.ecfg["timeframe"] == "M15":
            self._check_event(bar, "M15")

        # D) confirmación M15
        signal = self._m15_step(bar, idx)

        # E) estructura M15
        self._update_m15_structure(bar)

        state = self._state(bar, signal)
        self._log_state(state)
        return state

    def finalize(self) -> list[dict]:
        last = self.m15_bars[-1] if self.m15_bars else None
        evs = self.broker.finalize(last)
        for ev in evs:
            self._order_event(ev)
        return evs

    # ============================================================ H4 sync
    def _sync_setup(self, t: datetime) -> None:
        s = self.h4a.setup
        # órdenes pendientes de setups invalidados o reemplazados
        stale_ids = {o.signal["setup_id"] for o in self.broker.pending
                     if s is None or o.signal["setup_id"] != s.id or s.invalidated_at is not None}
        for sid in stale_ids:
            for ev in self.broker.cancel_pending("ORDEN_CANCELADA_CAMBIO_H4", t, setup_id=sid):
                self._order_event(ev)
        if self.tracker is not None:
            stale = s is None or s.id != self.tracker.setup_id or s.invalidated_at is not None
            if stale:
                if self.window is not None and self.window["status"] == "SEARCHING":
                    self._discard(t, "M15_CANCELADO_CAMBIO_H4",
                                  "El setup H4 cambió o se invalidó con la ventana M15 abierta", self.tracker.setup_id)
                elif not self.tracker.complete:
                    self._discard(t, "EVENTO_NO_OCURRIDO",
                                  f"Setup H4 {self.tracker.setup_id} terminó sin evento habilitante completo "
                                  f"(hechos: {[e['type'] for e in self.tracker.done]})", self.tracker.setup_id)
                self.tracker = None
                self.window = None
        status, _, _, _ = self.h4a.status(self.required)
        if status == "READY" and self.tracker is None:
            self.tracker = EventTracker(self.ecfg, s.id, s.ready_since(self.required))
            self.journal.write("events", {"kind": "h4_ready", "time": iso(t), "setup_id": s.id,
                                          "ready_since": iso(self.tracker.ready_since), "setup": s.to_dict()})
            self.alerts.emit("H4_LISTO", iso(t), f"Setup H4 {s.id} listo; esperando {self.tracker.sequence}")

    def _check_event(self, bar: Candle, tf: str) -> None:
        if self.tracker is None or self.tracker.complete:
            return
        if self.h4a.status(self.required)[0] != "READY":
            return
        s = self.h4a.setup
        rec = self.tracker.check(bar, tf, s)
        if rec is None:
            return
        self.journal.write("events", {"kind": "enabling_event", **rec})
        self.alerts.emit("EVENTO_H4", rec["time"], f"Evento {rec['type']} ({tf}) en setup {s.id}")
        if self.tracker.complete:
            self.window = {"setup_id": s.id, "enabled_from": rec["_time"], "event_bar_open": rec["_bar_open"],
                           "events": self.tracker.public(), "bars": 0, "status": "SEARCHING",
                           "last_reason": ("M15_HABILITADO", "M15 habilitado desde la siguiente vela")}
            self.journal.write("events", {"kind": "m15_enabled", "time": rec["time"], "setup_id": s.id,
                                          "enabled_from": rec["time"]})

    # ============================================================ M15
    def _m15_step(self, bar: Candle, idx: int) -> dict | None:
        w = self.window
        if w is None or w["status"] != "SEARCHING" or bar.open_time < w["enabled_from"]:
            return None
        w["bars"] += 1
        conf = self._confirmation(bar, idx, w)
        signal = self._build_signal(bar, idx, w, conf) if conf is not None else None
        if signal is None and w["bars"] >= self.mcfg["window_max_bars"]:
            self._expire(bar.close_time, w)
        return signal

    def _confirmation(self, bar: Candle, idx: int, w: dict) -> dict | None:
        c = self.mcfg["confirmation"]
        src = bar.close if c["break_source"] == "close" else bar.low
        ref = None
        for sw in reversed(self._active_lows):
            if sw.confirmed_at > bar.open_time:
                continue
            if c["reference_swing"] == "swing_low_formed_after_event" and sw.time < w["enabled_from"]:
                break
            ref = sw
            break
        if ref is None:
            w["last_reason"] = ("M15_SIN_SWING_REFERENCIA", "Sin swing low M15 de referencia válido")
            return None
        if src < ref.price:
            return {"type": c["type"], "label": c.get("label"), "time": iso(bar.close_time),
                    "bar_open_time": iso(bar.open_time), "reference_swing": ref.to_dict(),
                    "break_price": src, "_idx": idx}
        w["last_reason"] = ("M15_ESPERANDO_CONFIRMACION", f"Esperando ruptura ({c['break_source']}) de {ref.price}")
        return None

    def _leg_high(self, bar: Candle, idx: int, w: dict) -> tuple[float, int] | None:
        if self.mcfg["leg_high"] == "highest_high_from_event_bar":
            start = bisect_left(self._open_times, w["event_bar_open"])
            if start > idx:
                return None
            j = max(range(start, idx + 1), key=lambda j: (self.m15_bars[j].high, j))
            return self.m15_bars[j].high, j
        for sw in reversed(self.m15_sd.highs):
            if sw.confirmed_at <= bar.open_time:
                return sw.price, sw.index
        return None

    def _m15_zone(self, leg_idx: int, idx: int, w: dict) -> dict | None:
        e = self.mcfg["entry"]
        start = bisect_left(self._open_times, w["event_bar_open"])
        if e["zone_type"] == "order_block":
            for j in range(leg_idx, start - 1, -1):
                b = self.m15_bars[j]
                if b.bullish:
                    low = b.low if e["ob_zone"] == "high_low" else b.open
                    return {"kind": "order_block", "low": low, "high": b.high, "time": iso(b.open_time)}
            return None
        for j in range(leg_idx + 2, idx + 1):
            a, c = self.m15_bars[j - 2], self.m15_bars[j]
            if a.low > c.high:
                return {"kind": "fvg", "low": c.high, "high": a.low, "time": iso(self.m15_bars[j - 1].open_time)}
        return None

    def _build_signal(self, bar: Candle, idx: int, w: dict, conf: dict) -> dict | None:
        t = bar.close_time
        s = self.h4a.setup
        status, _, _, _ = self.h4a.status(self.required)
        if status != "READY" or self.h4a.trend != "BEARISH":  # defensa en profundidad
            self._discard(t, "H4_NO_LISTO_EN_CONFIRMACION", f"Estado H4 {status}", w["setup_id"])
            return None
        leg = self._leg_high(bar, idx, w)
        if leg is None:
            self._discard(t, "M15_SIN_MAXIMO_DE_TRAMO", "No se pudo determinar el máximo del tramo M15", s.id)
            return None
        e = self.mcfg["entry"]
        if e["type"] == "market_next_open":
            entry = {"type": "market_next_open", "price_ref": bar.close}
        else:
            zone = self._m15_zone(leg[1], idx, w)
            if zone is None:
                self._discard(t, "M15_ZONA_NO_ENCONTRADA", f"Sin {e['zone_type']} M15 para la orden límite", s.id)
                return None
            lvl = {"proximal": zone["low"], "midpoint": (zone["low"] + zone["high"]) / 2,
                   "distal": zone["high"]}[e["zone_level"]]
            entry = {"type": "limit_at_zone", "limit_price": lvl, "price_ref": lvl, "zone": zone,
                     "expiry_bars": e["expiry_bars"]}
        if get(self.cfg, "h4.incentive.enabled") is True and get(self.cfg, "h4.incentive.entry_must_be_in_premium"):
            if s.premium_price is None or entry["price_ref"] < s.premium_price:
                self._discard(t, "ENTRADA_FUERA_DE_PREMIUM",
                              f"Precio ref {entry['price_ref']} < premium {s.premium_price}", s.id)
                return None
        if self.broker.capacity_left() <= 0:
            self._discard(t, "MAX_OPERACIONES", "Límite de operaciones abiertas/pendientes alcanzado", s.id)
            return None
        signal = {
            "signal_id": self._signal_seq, "time": iso(t), "direction": "SHORT", "setup_id": s.id,
            "h4_status": status, "h4_trend": self.h4a.trend, "h4_last_close": iso(self.h4a.last_close_time),
            "h4_setup": s.to_dict(), "events": w["events"], "event_time": iso(w["enabled_from"]),
            "m15_enabled_from": iso(w["enabled_from"]),
            "confirmation": {k: v for k, v in conf.items() if not k.startswith("_")},
            "leg_high": {"price": leg[0], "time": iso(self.m15_bars[leg[1]].open_time)},
            "entry": entry,
            "refs": {"m15_leg_high": leg[0],
                     "h4_valid_high": s.valid_high.price if s.valid_high else None,
                     "h4_poi_high": s.poi.high if s.poi else None,
                     "h4_range_low": s.range_low},
        }
        self._signal_seq += 1
        order = self.broker.submit(signal, t)
        self.journal.write("entries", signal)
        self.journal.write("orders", {"kind": "order_submitted", "time": iso(t), "order_id": order.order_id,
                                      "signal_id": signal["signal_id"], "type": order.type,
                                      "limit_price": order.limit_price})
        self.alerts.emit("ENTRADA_SHORT", iso(t),
                         f"Señal corta {signal['signal_id']} setup {s.id} ({entry['type']})", signal)
        w["status"] = "SIGNALLED"
        if get(self.cfg, "execution.one_signal_per_setup"):
            s.consumed_at, s.consumed_reason = t, "señal emitida (one_signal_per_setup)"
            self.tracker = None
        else:
            self.tracker = EventTracker(self.ecfg, s.id, t)
        self.window = None
        return signal

    def _expire(self, t: datetime, w: dict) -> None:
        s = self.h4a.setup
        self._discard(t, "M15_VENTANA_EXPIRADA",
                      f"{w['bars']} velas M15 sin confirmación válida (último motivo: {w['last_reason'][0]})",
                      w["setup_id"])
        if get(self.cfg, "execution.after_window_expiry") == "consume_setup":
            s.consumed_at, s.consumed_reason = t, "ventana M15 expirada"
            self.tracker = None
        else:
            self.tracker = EventTracker(self.ecfg, s.id, t)
        self.window = None

    def _update_m15_structure(self, bar: Candle) -> None:
        src = bar.close if self.mcfg["confirmation"]["break_source"] == "close" else bar.low
        self._active_lows = [s for s in self._active_lows
                             if not (s.confirmed_at <= bar.open_time and src < s.price)]
        for sw in self.m15_sd.update(bar):
            if sw.kind == "low":
                self._active_lows.append(sw)

    # ============================================================ registro
    def _discard(self, t: datetime, code: str, detail: str, setup_id: int | None) -> None:
        rec = {"time": iso(t), "code": code, "detail": detail, "setup_id": setup_id}
        self._bar_discards.append(rec)
        self.journal.write("discards", rec)

    def _order_event(self, ev: dict) -> None:
        self.journal.write("orders", ev)
        if ev["kind"] in ("order_rejected", "order_cancelled"):
            self._discard_from_order(ev)
        self.alerts.emit(ev["kind"].upper(), ev["time"], str({k: v for k, v in ev.items() if k not in ("kind", "time")}))

    def _discard_from_order(self, ev: dict) -> None:
        rec = {"time": ev["time"], "code": ev["code"], "detail": ev.get("detail", ev["kind"]),
               "setup_id": None, "signal_id": ev.get("signal_id")}
        self._bar_discards.append(rec)
        self.journal.write("discards", rec)

    def _state(self, bar: Candle, signal: dict | None) -> SignalState:
        status, missing, code, detail = self.h4a.status(self.required)
        s = self.h4a.setup
        tr = self.tracker
        w = self.window
        events = tr.public() if tr else (signal["events"] if signal else [])
        if signal is not None:
            m15, action, rc, rd = "SIGNALLED", "ENTRY_SIGNAL", "ENTRADA_M15", (
                f"Confirmación {signal['confirmation']['type']} tras evento H4; orden simulada {signal['entry']['type']}")
            status = signal["h4_status"]
        elif self._bar_discards:
            d = self._bar_discards[-1]
            m15, action, rc, rd = ("DISABLED", "WAIT", d["code"], d["detail"])
        elif status != "READY":
            m15, action, rc, rd = "DISABLED", "WAIT", code, detail
        elif tr is not None and not tr.complete:
            m15, action, rc, rd = "DISABLED", "WAIT", "ESPERANDO_EVENTO_H4", f"Siguiente evento: {tr.next_event}"
        elif w is not None and w["status"] == "SEARCHING":
            if bar.open_time < w["enabled_from"]:
                m15, action, rc, rd = "WAITING_NEXT_BAR", "WAIT", "M15_HABILITADO", "M15 se analiza desde la siguiente vela"
            else:
                m15, action = "SEARCHING", "WAIT"
                rc, rd = w["last_reason"]
        else:
            m15, action, rc, rd = "DISABLED", "WAIT", "SIN_ACTIVIDAD", "Sin setup activo para buscar entrada"
        last_ev = events[-1] if events else None
        ts = {"bar_open": iso(bar.open_time), "bar_close": iso(bar.close_time),
              "h4_last_close": iso(self.h4a.last_close_time),
              "h4_setup_created": iso(s.created_at) if s else None,
              "h4_ready_since": iso(tr.ready_since) if tr else None,
              "event_time": last_ev["time"] if (last_ev and (tr is None or tr.complete)) else None,
              "m15_enabled_from": iso(w["enabled_from"]) if w else (signal["m15_enabled_from"] if signal else None),
              "confirmation_time": signal["confirmation"]["time"] if signal else None}
        return SignalState(time=iso(bar.close_time), bar_open_time=iso(bar.open_time), h4_status=status,
                           h4_trend=self.h4a.trend, h4_setup_id=s.id if s else None, h4_missing=missing,
                           h4_event=last_ev, h4_events_done=events, h4_next_event=tr.next_event if tr else None,
                           m15_status=m15, action=action, reason_code=rc, reason=rd, timestamps=ts, signal=signal)

    def _log_state(self, st: SignalState) -> None:
        key = (st.h4_status, st.h4_setup_id, st.m15_status, st.reason_code, len(st.h4_events_done), st.action)
        if self.signal_log_mode == "every_bar" or key != self._last_key or st.action == "ENTRY_SIGNAL":
            d = st.to_dict()
            if d["signal"] is not None:
                d["signal"] = {"signal_id": d["signal"]["signal_id"]}
            self.journal.write("signals", d)
        self._last_key = key
