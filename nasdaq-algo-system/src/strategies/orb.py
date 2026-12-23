"""Estrategia A · ruptura del rango de apertura (ORB), modular y sin información futura.

Por sesión (velas RTH de 1 min, alineadas a 09:30 ET):
- rango de apertura de N minutos (5/15/30): máximo y mínimo de las primeras N velas de 1 min;
- la ruptura se detecta con el CIERRE de una vela del marco `tf` (1 o 5 min) por encima/debajo del rango;
- modelo «immediate»: entrada al cierre de la vela de ruptura;
- modelo «retest»: tras la ruptura, el precio vuelve a tocar el borde (en `retest_bars` velas) y una vela cierra de
  nuevo fuera del rango → entrada en ese cierre;
- stop: otro lado del rango, mitad del rango o k·ATR; objetivo: R múltiplo del riesgo (o ninguno);
- variables de contexto en el momento de la señal (fuerza de la vela, volumen relativo, distancia al VWAP en σ,
  pendiente del VWAP, sesgo EMA20/50 de 5 min) para filtrar después; no se usan valores posteriores a la señal.
Las señales no se operan aquí: el motor de backtest (fase 6) las ejecuta.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np


@dataclass
class ORBParams:
    or_minutes: int = 15
    tf: int = 5                       # marco de la vela de ruptura (1 o 5 min)
    model: str = "immediate"          # "immediate" | "retest"
    retest_bars: int = 6
    stop: str = "range"               # "range" | "mid" | "atr"
    atr_mult: float = 1.0
    target_r: float | None = 2.0
    last_entry_min: int = 720         # 12:00 ET (minutos desde medianoche)
    max_signals: int = 1              # por sesión


@dataclass
class Signal:
    session: object
    bar: int                          # índice de la vela de 1 min en la que se cierra la vela de señal
    direction: int                    # +1 largo / −1 corto
    entry: float
    stop: float
    target: float | None
    strategy: str
    features: dict = field(default_factory=dict)


def _bars(m1: np.ndarray, tf: int):
    """Agrupa velas de 1 min (o,h,l,c,v) en bloques de tf; devuelve (o,h,l,c,v, índice de 1 min del cierre)."""
    n = len(m1) // tf
    x = m1[: n * tf].reshape(n, tf, 5)
    return (x[:, 0, 0], x[:, :, 1].max(1), x[:, :, 2].min(1), x[:, -1, 3], x[:, :, 4].sum(1),
            np.arange(n) * tf + tf - 1)


def orb_signals(session, m1: np.ndarray, p: ORBParams, ctx: dict | None = None) -> list[Signal]:
    """m1: matriz (minutos RTH, 5) con open, high, low, close, volume desde 09:30. ctx: arrays por minuto de 1 min
    precalculados (vwap, vwap_sd, atr5 por minuto, ema20_5, ema50_5, relvol) indexados igual que m1."""
    ctx = ctx or {}
    if len(m1) < p.or_minutes + p.tf or np.isnan(m1[: p.or_minutes, 3]).any():
        return []
    orh, orl = np.nanmax(m1[: p.or_minutes, 1]), np.nanmin(m1[: p.or_minutes, 2])
    rng = orh - orl
    if rng <= 0:
        return []
    o, h, l, c, v, cierre = _bars(m1, p.tf)
    first = int(np.ceil(p.or_minutes / p.tf))
    out: list[Signal] = []
    broke, side, k_break = False, 0, -1
    for k in range(first, len(c)):
        i1 = int(cierre[k]); minute = 570 + i1 + 1
        if minute > p.last_entry_min or np.isnan(c[k]):
            break
        if p.model == "immediate" or not broke:
            d = 1 if c[k] > orh else -1 if c[k] < orl else 0
            if d and not broke:
                broke, side, k_break = True, d, k
                if p.model == "immediate":
                    out.append(_make(session, i1, d, c[k], orh, orl, p, ctx, o[k], h[k], l[k], "ORB inmediata"))
                    break
            continue
        # modelo retest: tras la ruptura, toque del borde y nuevo cierre fuera
        if k - k_break > p.retest_bars:
            break
        edge = orh if side == 1 else orl
        toca = l[k] <= edge if side == 1 else h[k] >= edge
        if (side == 1 and c[k] < orl) or (side == -1 and c[k] > orh):
            break                                     # ruptura falsa completa: se anula
        if toca and ((side == 1 and c[k] > orh) or (side == -1 and c[k] < orl)):
            out.append(_make(session, i1, side, c[k], orh, orl, p, ctx, o[k], h[k], l[k], "ORB con retesteo"))
            break
    return out[: p.max_signals]


def _make(session, i1, d, entry, orh, orl, p, ctx, o, h, l, nombre):
    rng = orh - orl
    if p.stop == "range":
        stop = orl if d == 1 else orh
    elif p.stop == "mid":
        stop = (orh + orl) / 2
    else:
        stop = entry - d * p.atr_mult * float(ctx["atr"][i1])
    risk = abs(entry - stop)
    target = entry + d * p.target_r * risk if p.target_r else None
    g = lambda k: (float(ctx[k][i1]) if k in ctx and not np.isnan(ctx[k][i1]) else None)
    vw, sd = g("vwap"), g("vwap_sd")
    feat = {"or_high": orh, "or_low": orl, "or_range": rng, "risk_pts": risk,
            "fuerza_vela": (entry - o) / max(h - l, 1e-12) * d,
            "relvol": g("relvol"), "dist_vwap_sd": (entry - vw) / sd * d if vw and sd else None,
            "pendiente_vwap": g("vwap_slope"), "sesgo_ema": (np.sign(g("ema20") - g("ema50")) * d
                                                            if g("ema20") is not None and g("ema50") is not None else None)}
    return Signal(session, i1, d, float(entry), float(stop), target, f"{nombre} {p.or_minutes}m", feat)
