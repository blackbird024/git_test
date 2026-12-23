"""Motor de backtest por eventos sobre velas de 1 minuto de la sesión regular (09:30-16:00 ET).

Orden de eventos en cada minuto i:
  1. si hay posición: ¿toca el stop o el objetivo dentro de la vela i? Si toca los dos → se supone el STOP
     (sin datos de ticks; supuesto conservador). El stop se llena al precio del stop menos el deslizamiento (o a la
     apertura si la vela abre más allá: hueco).
  2. al CIERRE del minuto i la estrategia decide (salir / entrar) usando solo velas ≤ i.
  3. las órdenes de la estrategia se llenan al cierre de i («close», como el laboratorio) o a la apertura de i+1
     («next_open», más realista), siempre con el deslizamiento en contra.
  4. en el minuto `flat_min` (por defecto la vela que cierra a las 15:55) se cierra todo.
Costes: deslizamiento en ticks por lado + comisión por lado y contrato. Nunca se mantiene posición de un día a otro.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from src.data.specs import SPECS


@dataclass
class EngineConfig:
    symbol: str = "MNQ"
    fill: str = "close"                 # "close" | "next_open"
    slippage_ticks: float = 2.0         # por lado
    commission: float = 0.75            # USD por lado y contrato
    flat_min: int = 385                 # índice de la vela cuyo cierre es 15:55 ET (09:30 + 385 + 1 min)
    tp_slippage: bool = True            # conservador: el objetivo también paga deslizamiento


@dataclass
class RiskConfig:
    contracts: int = 1
    risk_pct: float | None = None       # si se da, contratos = riesgo / (stop · valor punto + costes)
    max_contracts: int = 5
    max_trades_day: int | None = None
    max_consec_losses_day: int | None = None
    max_daily_loss_usd: float | None = None
    start_equity: float = 50_000.0


@dataclass
class Action:
    kind: str                           # "enter" | "exit"
    direction: int = 0
    stop: float | None = None
    target: float | None = None
    tag: str = ""
    info: dict = field(default_factory=dict)


def run(days: dict, strategy, eng: EngineConfig = EngineConfig(), risk: RiskConfig = RiskConfig()) -> pd.DataFrame:
    spec = SPECS[eng.symbol]; pv = spec.point_value; slip = eng.slippage_ticks * spec.tick_size
    trades = []; equity = risk.start_equity
    for d in sorted(days):
        x = days[d]; m = x["m"]
        if not strategy.prepare(d, x):
            continue
        pos = 0; ent = stp = tgt = None; qty = 0; tag = ""; info = {}; t_in = None
        n_tr = 0; consec = 0; day_pnl = 0.0; off = False
        pending = None
        for i in range(len(m)):
            o, h, l, c = m[i, 0], m[i, 1], m[i, 2], m[i, 3]
            if np.isnan(c):
                continue
            if pending is not None:                   # llenado a la apertura de esta vela
                pos, qty, ent, stp, tgt, tag, info = pending[0], pending[1], o + pending[0] * slip, *pending[2:]
                t_in = i; pending = None
            if pos:
                hit_s = stp is not None and ((l <= stp) if pos == 1 else (h >= stp))
                hit_t = tgt is not None and ((h >= tgt) if pos == 1 else (l <= tgt))
                px = None
                if hit_s:
                    base = min(o, stp) if pos == 1 else max(o, stp)
                    px, why = base - pos * slip, "SL"
                elif hit_t:
                    px, why = (tgt - pos * slip if eng.tp_slippage else tgt), "TP"
                if px is not None:
                    r = _close(trades, d, t_in, i, pos, qty, ent, px, stp, tgt, why, tag, info, pv, eng)
                    day_pnl += r; equity += r; n_tr += 1; consec = consec + 1 if r <= 0 else 0; pos = 0
            if i >= eng.flat_min:
                if pos:
                    r = _close(trades, d, t_in, i, pos, qty, ent, c - pos * slip, stp, tgt, "CIERRE", tag, info, pv, eng)
                    day_pnl += r; equity += r; n_tr += 1; pos = 0
                break
            off = off or (risk.max_daily_loss_usd is not None and day_pnl <= -risk.max_daily_loss_usd) \
                      or (risk.max_trades_day is not None and n_tr >= risk.max_trades_day) \
                      or (risk.max_consec_losses_day is not None and consec >= risk.max_consec_losses_day)
            for a in strategy.on_bar(i, pos):
                if a.kind == "exit" and pos:
                    px = c - pos * slip if eng.fill == "close" else (m[i + 1, 0] - pos * slip)
                    r = _close(trades, d, t_in, i, pos, qty, ent, px, stp, tgt, "SALIDA", tag, info, pv, eng)
                    day_pnl += r; equity += r; n_tr += 1; consec = consec + 1 if r <= 0 else 0; pos = 0
                elif a.kind == "enter" and not pos and not off and pending is None:
                    ref = c if eng.fill == "close" else m[i + 1, 0]
                    q = _size(risk, equity, abs(ref - a.stop) if a.stop is not None else None, pv, eng, spec)
                    if q <= 0:
                        continue
                    if eng.fill == "close":
                        pos, qty, ent, stp, tgt, tag, info, t_in = a.direction, q, c + a.direction * slip, a.stop, a.target, a.tag, a.info, i
                    else:
                        pending = (a.direction, q, a.stop, a.target, a.tag, a.info)
    return pd.DataFrame(trades)


def _size(risk: RiskConfig, equity, stop_pts, pv, eng, spec) -> int:
    if risk.risk_pct is None or not stop_pts:
        return min(risk.contracts, risk.max_contracts)
    per = stop_pts * pv + 2 * (eng.commission + eng.slippage_ticks * spec.tick_value)
    return int(min(risk.max_contracts, np.floor(equity * risk.risk_pct / 100 / per)))


def _close(trades, d, i0, i1, pos, qty, ent, px, stp, tgt, why, tag, info, pv, eng):
    pnl = (pos * (px - ent) * pv - 2 * eng.commission) * qty
    risk_usd = abs(ent - stp) * pv * qty if stp is not None else np.nan
    trades.append({"session": d, "bar_in": i0, "bar_out": i1, "dir": pos, "qty": qty, "entry": ent, "exit": px,
                   "stop": stp, "target": tgt, "reason": why, "pnl": pnl, "R": pnl / risk_usd if risk_usd else np.nan,
                   "strategy": tag, **{k: v for k, v in info.items() if np.isscalar(v) or v is None}})
    return pnl
