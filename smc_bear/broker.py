"""Bróker SIMULADO (backtest / paper trading).

Este módulo NO envía órdenes a ningún mercado ni contiene conectores de bróker.
Solo direcciones cortas (SELL) están permitidas.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime

from .config import get
from .models import Candle, iso


@dataclass
class Order:
    order_id: int
    signal: dict
    type: str                    # "market" | "limit"
    created_at: datetime
    limit_price: float | None = None
    expiry_bars: int | None = None
    bars_waited: int = 0


@dataclass
class Trade:
    trade_id: int
    order: Order
    fill_bar_open: datetime
    fill_bar_close: datetime
    entry_raw: float
    entry: float
    sl: float
    tp: float
    qty: float
    risk_cash: float
    opened_on_limit_bar: bool
    exit_time: datetime | None = None
    exit_raw: float | None = None
    exit: float | None = None
    exit_reason: str | None = None
    pnl: float | None = None
    r_multiple: float | None = None
    balance_after: float | None = None
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        sig = self.order.signal
        return {
            "trade_id": self.trade_id, "signal_id": sig["signal_id"], "setup_id": sig["setup_id"],
            "direction": sig["direction"], "h4_trend_at_signal": sig["h4_trend"],
            "h4_status_at_signal": sig["h4_status"], "event_time": sig["event_time"],
            "confirmation_time": sig["confirmation"]["time"], "signal_time": sig["time"],
            "order_type": self.order.type, "fill_bar_open": iso(self.fill_bar_open),
            "fill_bar_close": iso(self.fill_bar_close), "entry_raw": self.entry_raw, "entry": self.entry,
            "sl": self.sl, "tp": self.tp, "qty": self.qty, "risk_cash": self.risk_cash,
            "exit_time": iso(self.exit_time), "exit_raw": self.exit_raw, "exit": self.exit,
            "exit_reason": self.exit_reason, "pnl": self.pnl, "r_multiple": self.r_multiple,
            "balance_after": self.balance_after, "notes": "; ".join(self.notes),
        }


class SimBroker:
    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.balance: float = float(get(cfg, "risk.initial_equity"))
        self.pending: list[Order] = []
        self.open: list[Trade] = []
        self.closed: list[Trade] = []
        self._oid = 1
        self._tid = 1

    # ------------------------------------------------------------ órdenes
    def capacity_left(self) -> int:
        return get(self.cfg, "execution.max_open_trades") - len(self.pending) - len(self.open)

    def submit(self, signal: dict, created_at: datetime) -> Order:
        if signal.get("direction") != "SHORT":
            raise ValueError("SimBroker solo acepta operaciones cortas (SHORT)")
        e = signal["entry"]
        o = Order(self._oid, signal, "market" if e["type"] == "market_next_open" else "limit", created_at,
                  limit_price=e.get("limit_price"), expiry_bars=e.get("expiry_bars"))
        self._oid += 1
        self.pending.append(o)
        return o

    def cancel_pending(self, reason: str, t: datetime, setup_id: int | None = None) -> list[dict]:
        out = []
        for o in list(self.pending):
            if setup_id is None or o.signal["setup_id"] == setup_id:
                self.pending.remove(o)
                out.append({"kind": "order_cancelled", "time": iso(t), "order_id": o.order_id,
                            "signal_id": o.signal["signal_id"], "code": reason})
        return out

    # ------------------------------------------------------------ simulación
    def on_bar(self, bar: Candle) -> list[dict]:
        events: list[dict] = []
        for o in list(self.pending):
            fill_raw = None
            if o.type == "market":
                fill_raw = bar.open
            else:
                o.bars_waited += 1
                if bar.high >= o.limit_price:
                    fill_raw = max(o.limit_price, bar.open)
            if fill_raw is not None:
                self.pending.remove(o)
                events += self._open_trade(o, fill_raw, bar)
            elif o.type == "limit" and o.bars_waited >= o.expiry_bars:
                self.pending.remove(o)
                events.append({"kind": "order_cancelled", "time": iso(bar.close_time), "order_id": o.order_id,
                               "signal_id": o.signal["signal_id"], "code": "ORDEN_LIMITE_EXPIRADA"})
        for tr in list(self.open):
            ev = self._manage(tr, bar)
            if ev:
                events.append(ev)
        return events

    def _costs(self) -> tuple[float, float, float, float]:
        basis = get(self.cfg, "costs.price_basis")
        spread = float(get(self.cfg, "costs.spread"))
        entry_spread = spread / 2 if basis == "mid" else 0.0
        exit_spread = spread / 2 if basis == "mid" else spread
        return entry_spread, exit_spread, float(get(self.cfg, "costs.slippage")), float(get(self.cfg, "costs.commission_per_unit_per_side"))

    def _open_trade(self, o: Order, fill_raw: float, bar: Candle) -> list[dict]:
        sig = o.signal
        entry_spread, _, slip, _ = self._costs()
        entry = fill_raw - entry_spread - (slip if o.type == "market" else 0.0)
        refs = sig["refs"]
        sl_cfg = get(self.cfg, "risk.stop_loss")
        buf = float(sl_cfg["buffer"])
        st = sl_cfg["type"]
        if st == "fixed_distance":
            sl = entry + float(sl_cfg["distance"])
        else:
            ref = {"m15_leg_high": refs.get("m15_leg_high"), "h4_valid_high": refs.get("h4_valid_high"),
                   "h4_poi_high": refs.get("h4_poi_high")}[st]
            sl = None if ref is None else ref + buf
        tp_cfg = get(self.cfg, "risk.take_profit")
        reject = None
        if sl is None:
            reject = "SL_SIN_REFERENCIA"
        elif sl <= entry:
            reject = f"SL_INVALIDO (sl={sl} <= entrada={entry})"
        tp = None
        if reject is None:
            if tp_cfg["type"] == "rr_multiple":
                tp = entry - float(tp_cfg["value"]) * (sl - entry)
            elif tp_cfg["type"] == "fixed_distance":
                tp = entry - float(tp_cfg["value"])
            else:
                tp = refs.get("h4_range_low")
            if tp is None or tp >= entry:
                reject = f"TP_INVALIDO (tp={tp} >= entrada={entry})"
        qty = risk_cash = 0.0
        if reject is None:
            pv = float(get(self.cfg, "risk.point_value"))
            if get(self.cfg, "risk.sizing_mode") == "percent_equity":
                risk_cash = self.balance * float(get(self.cfg, "risk.risk_percent")) / 100.0
                qty = risk_cash / ((sl - entry) * pv)
            else:
                qty = float(get(self.cfg, "risk.fixed_quantity"))
            step = float(get(self.cfg, "risk.quantity_step"))
            if step > 0:
                qty = math.floor(qty / step + 1e-9) * step
            risk_cash = (sl - entry) * pv * qty
            if qty <= 0:
                reject = "CANTIDAD_CERO_TRAS_REDONDEO"
        if reject is not None:
            return [{"kind": "order_rejected", "time": iso(bar.close_time), "order_id": o.order_id,
                     "signal_id": sig["signal_id"], "code": reject.split(" ")[0], "detail": reject}]
        tr = Trade(self._tid, o, bar.open_time, bar.close_time, fill_raw, entry, sl, tp, qty, risk_cash,
                   opened_on_limit_bar=(o.type == "limit"))
        self._tid += 1
        self.open.append(tr)
        return [{"kind": "trade_opened", "time": iso(bar.close_time), "trade_id": tr.trade_id,
                 "signal_id": sig["signal_id"], "entry": entry, "sl": sl, "tp": tp, "qty": qty}]

    def _manage(self, tr: Trade, bar: Candle) -> dict | None:
        policy = get(self.cfg, "execution.same_bar_sl_tp_policy")
        exit_raw = reason = None
        new_this_bar = tr.fill_bar_open == bar.open_time
        if not new_this_bar:
            if bar.open >= tr.sl:
                exit_raw, reason = bar.open, "SL_GAP"
            elif bar.open <= tr.tp:
                exit_raw, reason = bar.open, "TP_GAP"
        if exit_raw is None:
            hit_sl = bar.high >= tr.sl
            hit_tp = bar.low <= tr.tp
            if hit_sl and hit_tp:
                tr.notes.append(f"SL y TP en la misma vela {iso(bar.open_time)}: política {policy}")
                exit_raw, reason = (tr.sl, "SL") if policy == "sl_first" else (tr.tp, "TP")
            elif hit_sl:
                exit_raw, reason = tr.sl, "SL"
            elif hit_tp:
                exit_raw, reason = tr.tp, "TP"
        if exit_raw is None:
            return None
        self._close(tr, exit_raw, reason, bar.close_time)
        return {"kind": "trade_closed", "time": iso(bar.close_time), "trade_id": tr.trade_id,
                "exit": tr.exit, "reason": reason, "pnl": tr.pnl, "r": tr.r_multiple}

    def _close(self, tr: Trade, exit_raw: float, reason: str, t: datetime) -> None:
        _, exit_spread, slip, comm = self._costs()
        exit_px = exit_raw + exit_spread + (slip if reason in ("SL", "SL_GAP", "TP_GAP", "FIN_DE_DATOS") else 0.0)
        pv = float(get(self.cfg, "risk.point_value"))
        pnl = (tr.entry - exit_px) * tr.qty * pv - comm * tr.qty * 2
        self.balance += pnl
        tr.exit_time, tr.exit_raw, tr.exit, tr.exit_reason = t, exit_raw, exit_px, reason
        tr.pnl = pnl
        tr.r_multiple = pnl / tr.risk_cash if tr.risk_cash else None
        tr.balance_after = self.balance
        self.open.remove(tr)
        self.closed.append(tr)

    def finalize(self, last_bar: Candle | None) -> list[dict]:
        """Al final de los datos: cancela pendientes y cierra a precio de cierre (marcado)."""
        events = []
        if last_bar is None:
            return events
        events += self.cancel_pending("FIN_DE_DATOS", last_bar.close_time)
        for tr in list(self.open):
            tr.notes.append("cerrada artificialmente al final de los datos")
            self._close(tr, last_bar.close, "FIN_DE_DATOS", last_bar.close_time)
            events.append({"kind": "trade_closed", "time": iso(last_bar.close_time), "trade_id": tr.trade_id,
                           "exit": tr.exit, "reason": "FIN_DE_DATOS", "pnl": tr.pnl, "r": tr.r_multiple})
        return events
