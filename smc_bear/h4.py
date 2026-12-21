"""Análisis de dirección H4: estructura, BOS bajista, alto válido, IDM, POI y premium.

Todo se calcula solo con velas H4 cerradas. Cada componente guarda
``available_at`` (momento en que se conoce) para impedir usarlo antes.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from .config import computed_components, get
from .models import Candle, iso
from .swings import Swing, SwingDetector


@dataclass
class Level:
    price: float
    index: int
    time: datetime          # open_time de la vela H4 de referencia
    available_at: datetime  # momento en que el nivel se conoce

    def to_dict(self) -> dict:
        return {"price": self.price, "index": self.index, "time": iso(self.time), "available_at": iso(self.available_at)}


@dataclass
class Zone:
    kind: str
    low: float              # límite proximal (oferta)
    high: float             # límite distal (oferta)
    index: int
    time: datetime
    available_at: datetime

    def to_dict(self) -> dict:
        return {"kind": self.kind, "low": self.low, "high": self.high, "index": self.index,
                "time": iso(self.time), "available_at": iso(self.available_at)}


@dataclass
class H4Setup:
    id: int
    created_at: datetime        # cierre de la vela H4 del BOS
    bos_index: int
    bos_bar_open: datetime
    bos_level: float            # precio del swing low roto
    broken_swing: dict
    leg_start_index: int
    range_low: float
    valid_high: Level | None = None
    idm: Level | None = None
    idm_pending: bool = False
    poi: Zone | None = None
    premium_price: float | None = None
    notes: list[str] = field(default_factory=list)
    invalidated_at: datetime | None = None
    invalid_reason: str | None = None
    consumed_at: datetime | None = None
    consumed_reason: str | None = None

    @property
    def active(self) -> bool:
        return self.invalidated_at is None and self.consumed_at is None

    def has(self, comp: str) -> bool:
        return {"valid_high": self.valid_high is not None, "idm": self.idm is not None,
                "poi": self.poi is not None, "premium_zone": self.premium_price is not None}[comp]

    def available_at(self, comp: str) -> datetime:
        obj = {"valid_high": self.valid_high, "idm": self.idm, "poi": self.poi}.get(comp)
        return obj.available_at if obj is not None else self.created_at

    def ready_since(self, comps: set[str]) -> datetime:
        return max([self.created_at] + [self.available_at(c) for c in comps if self.has(c)])

    def to_dict(self) -> dict:
        return {
            "id": self.id, "created_at": iso(self.created_at), "bos_bar_open": iso(self.bos_bar_open),
            "bos_level": self.bos_level, "broken_swing": self.broken_swing,
            "range_low": self.range_low, "premium_price": self.premium_price,
            "valid_high": self.valid_high.to_dict() if self.valid_high else None,
            "idm": self.idm.to_dict() if self.idm else None, "idm_pending": self.idm_pending,
            "poi": self.poi.to_dict() if self.poi else None, "notes": list(self.notes),
            "invalidated_at": iso(self.invalidated_at), "invalid_reason": self.invalid_reason,
            "consumed_at": iso(self.consumed_at), "consumed_reason": self.consumed_reason,
        }


class H4Analyzer:
    def __init__(self, cfg: dict):
        s = cfg["h4"]["structure"]
        self.sd = SwingDetector(s["swing_left"], s["swing_right"], s["tie_rule"])
        self.break_source = s["break_source"]
        self.k = s["min_consecutive_bearish_breaks"]
        self.bull_ref_mode = s["bullish_break_reference"]
        comps = computed_components(cfg)
        self.vh_method = get(cfg, "h4.valid_high.method") if "valid_high" in comps else None
        self.idm_method = get(cfg, "h4.idm.method") if "idm" in comps else None
        self.idm_sd = (SwingDetector(get(cfg, "h4.idm.swing_left"), get(cfg, "h4.idm.swing_right"),
                                     get(cfg, "h4.idm.tie_rule")) if self.idm_method else None)
        self.poi_cfg = get(cfg, "h4.poi") if "poi" in comps else None
        self.inc = get(cfg, "h4.incentive") if get(cfg, "h4.incentive.enabled") is True else None
        self.inv_rules = list(get(cfg, "h4.invalidation_rules") or [])

        self.bars: list[Candle] = []
        self.breaks: list[dict] = []
        self.trend = "UNDEFINED"
        self.ref_low: Swing | None = None
        self.ref_high: Swing | None = None
        self.protected_high: Level | None = None
        self.setup: H4Setup | None = None
        self._next_id = 1
        self.last_close_time: datetime | None = None

    # ------------------------------------------------------------------ API
    def on_bar(self, bar: Candle) -> list[dict]:
        logs: list[dict] = []
        self.bars.append(bar)
        i = len(self.bars) - 1
        self.last_close_time = bar.close_time
        new_sw = self.sd.update(bar)
        new_idm = self.idm_sd.update(bar) if self.idm_sd else []
        if not bar.complete:
            logs.append(self._log(bar, "H4_VELA_INCOMPLETA", "Vela H4 remuestreada con menos de 16 velas M15"))

        if self.setup is not None and self.setup.invalidated_at is None:
            logs += self._maintain(bar, i, new_idm)

        lo_src = bar.close if self.break_source == "close" else bar.low
        hi_src = bar.close if self.break_source == "close" else bar.high
        bull_level = self._bull_reference()
        bear = self.ref_low is not None and lo_src < self.ref_low.price
        bull = bull_level is not None and hi_src > bull_level
        if bear and bull:
            self.breaks.append({"dir": "ambiguous", "index": i, "time": iso(bar.close_time)})
            self.ref_low = self.ref_high = None
            self.protected_high = None
            self._recompute_trend()
            logs.append(self._log(bar, "H4_RUPTURA_AMBIGUA",
                                  "La misma vela rompe al alza y a la baja; tendencia indefinida"))
            logs += self._invalidate(bar, "ruptura ambigua H4")
        elif bull:
            self.breaks.append({"dir": "bullish", "level": bull_level, "index": i, "time": iso(bar.close_time)})
            self.ref_high = None
            self.protected_high = None
            self._recompute_trend()
            logs.append(self._log(bar, "H4_RUPTURA_ALCISTA", f"Ruptura alcista de {bull_level}; tendencia={self.trend}"))
            logs += self._invalidate(bar, f"ruptura alcista H4 de {bull_level}")
        elif bear:
            broken = self.ref_low
            self.breaks.append({"dir": "bearish", "level": broken.price, "index": i, "time": iso(bar.close_time)})
            self.ref_low = None
            self._recompute_trend()
            logs.append(self._log(bar, "H4_RUPTURA_BAJISTA", f"Ruptura bajista de {broken.price}; tendencia={self.trend}"))
            if self.trend == "BEARISH":
                logs += self._create_setup(bar, i, broken)

        for s in new_sw:
            if s.kind == "high":
                self.ref_high = s
            else:
                self.ref_low = s
        return logs

    def status(self, required: set[str]) -> tuple[str, list[str], str, str]:
        """(estado, componentes_faltantes, código_motivo, detalle)."""
        if self.trend != "BEARISH":
            return "NOT_READY", [], "H4_NO_BAJISTA", f"Tendencia H4 = {self.trend}"
        s = self.setup
        if s is None:
            return "NOT_READY", [], "H4_SIN_SETUP", "Tendencia bajista sin setup registrado"
        if s.invalidated_at is not None:
            return "INVALIDATED", [], "H4_SETUP_INVALIDADO", s.invalid_reason or ""
        if s.consumed_at is not None:
            return "CONSUMED", [], "H4_SETUP_CONSUMIDO", s.consumed_reason or ""
        missing = sorted(c for c in required if not s.has(c))
        if missing:
            return "NOT_READY", missing, "H4_FALTAN_COMPONENTES", "Faltan: " + ", ".join(missing)
        return "READY", [], "H4_LISTO", f"Setup {s.id} completo"

    # ------------------------------------------------------------ internos
    def _log(self, bar: Candle, code: str, detail: str, **extra) -> dict:
        d = {"time": iso(bar.close_time), "h4_bar_open": iso(bar.open_time), "code": code, "detail": detail,
             "trend": self.trend, "setup_id": self.setup.id if self.setup else None}
        d.update(extra)
        return d

    def _bull_reference(self) -> float | None:
        if self.trend == "BEARISH" and self.bull_ref_mode == "valid_high" and self.protected_high is not None:
            return self.protected_high.price
        return self.ref_high.price if self.ref_high is not None else None

    def _recompute_trend(self) -> None:
        if not self.breaks:
            self.trend = "UNDEFINED"
            return
        last = self.breaks[-self.k:]
        if len(last) == self.k and all(b["dir"] == "bearish" for b in last):
            self.trend = "BEARISH"
        else:
            self.trend = "NOT_BEARISH"

    def _invalidate(self, bar: Candle, reason: str) -> list[dict]:
        s = self.setup
        if s is None or s.invalidated_at is not None:
            return []
        s.invalidated_at = bar.close_time
        s.invalid_reason = reason
        return [self._log(bar, "H4_SETUP_INVALIDADO", reason)]

    def _create_setup(self, bar: Candle, i: int, broken: Swing) -> list[dict]:
        logs = []
        if self.setup is not None and self.setup.invalidated_at is None:
            logs += self._invalidate(bar, f"reemplazado por nuevo BOS bajista en {iso(bar.close_time)}")
        prev = [b for b in self.breaks[:-1]]
        leg_start = prev[-1]["index"] + 1 if prev else 0
        s = H4Setup(id=self._next_id, created_at=bar.close_time, bos_index=i, bos_bar_open=bar.open_time,
                    bos_level=broken.price, broken_swing=broken.to_dict(), leg_start_index=leg_start,
                    range_low=bar.low)
        self._next_id += 1
        self.setup = s
        t = bar.close_time

        # --- alto válido
        if self.vh_method:
            vh = self._valid_high(i, leg_start, t)
            if vh is None:
                s.notes.append(f"alto válido no encontrado (método {self.vh_method})")
            else:
                s.valid_high = vh
                self.protected_high = vh

        # --- IDM
        if self.idm_method == "last_internal_swing_high_between_valid_high_and_bos":
            if s.valid_high is None:
                s.notes.append("IDM no calculable sin alto válido")
            else:
                cands = [x for x in self.idm_sd.highs if s.valid_high.index < x.index < i]
                if cands:
                    self._set_idm(s, cands[-1], t)
                else:
                    s.notes.append("sin swing interno entre alto válido y BOS para IDM")
        elif self.idm_method == "first_internal_swing_high_after_bos":
            s.idm_pending = True

        # --- POI
        if self.poi_cfg is not None:
            if s.valid_high is None:
                s.notes.append("POI no calculable sin alto válido")
            else:
                s.poi = self._poi(s, i, t)
                if s.poi is None:
                    s.notes.append(f"POI ({self.poi_cfg.get('type')}) no encontrado")

        # --- zona de incentivo
        self._update_premium(s)
        if self.inc is not None and self.inc.get("poi_must_be_in_premium") and s.poi is not None:
            if s.premium_price is None or s.poi.low < s.premium_price:
                s.notes.append(f"POI descartado: no está en premium (POI low={s.poi.low}, premium={s.premium_price})")
                s.poi = None

        logs.append(self._log(bar, "H4_SETUP_CREADO", f"Setup {s.id} por BOS bajista", setup=s.to_dict()))
        return logs

    def _valid_high(self, i: int, leg_start: int, t: datetime) -> Level | None:
        m = self.vh_method
        if m == "highest_high_of_leg":
            j = max(range(leg_start, i + 1), key=lambda j: (self.bars[j].high, -j))
            return Level(self.bars[j].high, j, self.bars[j].open_time, t)
        if m == "last_swing_high_before_bos":
            cands = [x for x in self.sd.highs if x.index < i]
        elif m == "highest_swing_high_of_leg":
            cands = [x for x in self.sd.highs if leg_start <= x.index <= i]
            cands = [max(cands, key=lambda x: (x.price, -x.index))] if cands else []
        else:
            raise ValueError(m)
        if not cands:
            return None
        x = cands[-1]
        return Level(x.price, x.index, x.time, t)

    def _set_idm(self, s: H4Setup, sw: Swing, t: datetime) -> bool:
        if s.valid_high is not None and sw.price >= s.valid_high.price:
            s.notes.append(f"IDM candidato {sw.price} descartado: no está por debajo del alto válido")
            return False
        s.idm = Level(sw.price, sw.index, sw.time, max(t, sw.confirmed_at))
        s.idm_pending = False
        return True

    def _poi(self, s: H4Setup, i: int, t: datetime) -> Zone | None:
        vh = s.valid_high
        ptype = self.poi_cfg["type"]
        if ptype == "order_block":
            lb = self.poi_cfg["ob_lookback_bars"]
            for j in range(vh.index, max(s.leg_start_index, vh.index - lb) - 1, -1):
                b = self.bars[j]
                if b.bullish:
                    low = b.low if self.poi_cfg["ob_zone"] == "high_low" else b.open
                    return Zone("order_block", low, b.high, j, b.open_time, t)
            return None
        if ptype == "fvg":
            gaps = []
            for j in range(vh.index + 2, i + 1):
                a, c = self.bars[j - 2], self.bars[j]
                if a.low > c.high:
                    gaps.append(Zone("fvg", c.high, a.low, j - 1, self.bars[j - 1].open_time, t))
            if not gaps:
                return None
            return gaps[0] if self.poi_cfg["fvg_selection"] == "first_in_leg" else gaps[-1]
        raise ValueError(ptype)

    def _update_premium(self, s: H4Setup) -> None:
        if self.inc is None or s.valid_high is None:
            return
        f = self.inc["premium_fraction"]
        s.premium_price = s.range_low + f * (s.valid_high.price - s.range_low)

    def _maintain(self, bar: Candle, i: int, new_idm: list[Swing]) -> list[dict]:
        s = self.setup
        logs = []
        if self.inc is not None and self.inc["range_low"] == "lowest_low_since_bos" and bar.low < s.range_low:
            s.range_low = bar.low
            self._update_premium(s)
        if s.idm_pending:
            for sw in new_idm:
                if sw.index > s.bos_index and self._set_idm(s, sw, bar.close_time):
                    logs.append(self._log(bar, "H4_IDM_DETECTADO", f"IDM {sw.price}", idm=s.idm.to_dict()))
                    break
        for rule in self.inv_rules:
            vh, poi = s.valid_high, s.poi
            hit = ((rule == "close_above_valid_high" and vh is not None and bar.close > vh.price)
                   or (rule == "wick_above_valid_high" and vh is not None and bar.high > vh.price)
                   or (rule == "close_above_poi_high" and poi is not None and bar.close > poi.high)
                   or (rule == "wick_above_poi_high" and poi is not None and bar.high > poi.high))
            if hit:
                logs += self._invalidate(bar, f"regla de invalidación {rule}")
                break
        return logs
