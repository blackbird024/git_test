"""Estrategia E · cruce de EMA rápida/lenta con VWAP (parametrizable). Velas de 5 min de la sesión.

Entrada al cierre de la vela k (el motor llena a la apertura siguiente):
  LARGO si la EMA rápida cruza por encima de la lenta en k (rápida_k > lenta_k y rápida_{k-1} ≤ lenta_{k-1})
        y, si `vwap_filter`, el cierre está por encima del VWAP de sesión (y, si `vwap_slope`, el VWAP sube).
  CORTO al revés.
Stop: `stop_mode` = "atr" (stop_atr × ATR14 de 5 min) | "points" (stop_pts) | "ema" (al otro lado de la EMA lenta
      menos un tick de margen). Objetivo: target_r × riesgo (None = sin objetivo).
Salida adicional: si `exit_on_cross`, cierre cuando las EMA se cruzan en contra (al cierre de la vela).
EMA y ATR son continuos entre sesiones y se reinician en cada cambio de contrato (precios sin ajustar).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from src.indicators.core import atr, ema, session_vwap


@dataclass
class EMAVWAPParams:
    fast: int = 9
    slow: int = 21
    vwap_filter: bool = True
    vwap_slope: bool = False
    slope_n: int = 6
    stop_mode: str = "atr"
    stop_atr: float = 1.5
    stop_pts: float = 30.0
    target_r: float | None = 2.0
    exit_on_cross: bool = True
    first_entry: int = 600          # 10:00 ET (minutos desde medianoche; deja formar la sesión)
    last_entry: int = 720           # 12:00 ET


def precompute(days: dict, p: EMAVWAPParams) -> dict:
    """Por sesión completa: EMA rápida/lenta, ATR14, VWAP y su pendiente en velas de 5 min (sin información futura)."""
    keys = [d for d in sorted(days) if days[d]["n"] == 390 and not np.isnan(days[d]["m"][:, 3]).any()]
    out, seg, last = {}, [], None

    def flush(seg):
        if not seg:
            return
        B = [days[d]["m"].reshape(78, 5, 5) for d in seg]
        h = np.concatenate([b[:, :, 1].max(1) for b in B]); l = np.concatenate([b[:, :, 2].min(1) for b in B])
        c = np.concatenate([b[:, -1, 3] for b in B]); v = np.concatenate([b[:, :, 4].sum(1) for b in B])
        ef, es, a = ema(c, p.fast), ema(c, p.slow), atr(h, l, c, 14)
        for j, d in enumerate(seg):
            sl = slice(78 * j, 78 * j + 78)
            vw, _ = session_vwap(h[sl], l[sl], c[sl], v[sl], np.zeros(78))
            slope = np.full(78, np.nan); slope[p.slope_n:] = vw[p.slope_n:] - vw[:-p.slope_n]
            out[d] = {"c": c[sl], "ef": ef[sl], "es": es[sl], "atr": a[sl], "vwap": vw, "slope": slope, "warm": j >= 2}
    for d in keys:
        ins = days[d]["instrument_id"]
        if last is not None and ins != last:
            flush(seg); seg = []
        seg.append(d); last = ins
    flush(seg)
    return out


def decide(x: dict, k: int, pos: int, p: EMAVWAPParams):
    """Decisión al cierre de la vela k. Devuelve ("exit", None) | ("enter", (dir, stop, target)) | (None, None)."""
    if k < 1 or not x["warm"]:
        return None, None
    up = x["ef"][k] > x["es"][k] and x["ef"][k - 1] <= x["es"][k - 1]
    dn = x["ef"][k] < x["es"][k] and x["ef"][k - 1] >= x["es"][k - 1]
    if pos and p.exit_on_cross and ((pos == 1 and dn) or (pos == -1 and up)):
        return "exit", None
    end = 570 + 5 * (k + 1)
    if pos or not (p.first_entry <= end <= p.last_entry) or not (up or dn):
        return None, None
    d = 1 if up else -1; c = x["c"][k]
    if p.vwap_filter and (c - x["vwap"][k]) * d <= 0:
        return None, None
    if p.vwap_slope and not (not np.isnan(x["slope"][k]) and np.sign(x["slope"][k]) == d):
        return None, None
    if p.stop_mode == "atr":
        stop = c - d * p.stop_atr * x["atr"][k]
    elif p.stop_mode == "points":
        stop = c - d * p.stop_pts
    else:
        stop = x["es"][k] - d * 0.25
    if (c - stop) * d <= 0.25:
        return None, None
    tgt = c + d * p.target_r * abs(c - stop) if p.target_r else None
    return "enter", (d, stop, tgt)
