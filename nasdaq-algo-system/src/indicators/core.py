"""Indicadores causales (cada valor en t usa solo información hasta el cierre de t). Entradas: arrays numpy."""
from __future__ import annotations

import numpy as np


def ema(x: np.ndarray, n: int) -> np.ndarray:
    a = 2.0 / (n + 1); out = np.empty_like(x, dtype=float); out[0] = x[0]
    for i in range(1, len(x)):
        out[i] = a * x[i] + (1 - a) * out[i - 1]
    return out


def rma(x: np.ndarray, n: int) -> np.ndarray:
    """Media de Wilder (la de ATR/ADX/RSI)."""
    a = 1.0 / n; out = np.empty_like(x, dtype=float); out[0] = x[0]
    for i in range(1, len(x)):
        out[i] = a * x[i] + (1 - a) * out[i - 1]
    return out


def true_range(h, l, c):
    pc = np.r_[c[0], c[:-1]]
    return np.maximum(h - l, np.maximum(np.abs(h - pc), np.abs(l - pc)))


def atr(h, l, c, n: int = 14):
    return rma(true_range(h, l, c), n)


def adx(h, l, c, n: int = 14):
    up = h - np.r_[h[0], h[:-1]]; dn = np.r_[l[0], l[:-1]] - l
    pdm = np.where((up > dn) & (up > 0), up, 0.0); mdm = np.where((dn > up) & (dn > 0), dn, 0.0)
    tr = rma(true_range(h, l, c), n)
    pdi = 100 * rma(pdm, n) / np.maximum(tr, 1e-12); mdi = 100 * rma(mdm, n) / np.maximum(tr, 1e-12)
    dx = 100 * np.abs(pdi - mdi) / np.maximum(pdi + mdi, 1e-12)
    return rma(dx, n), pdi, mdi


def session_vwap(h, l, c, v, session_id):
    """VWAP de sesión y desviación estándar ponderada por volumen; se reinicia en cada sesión."""
    tp = (h + l + c) / 3.0; v = np.asarray(v, float)
    vw = np.empty_like(tp); sd = np.empty_like(tp)
    s_pv = s_v = s_p2v = 0.0
    for i in range(len(tp)):
        if i == 0 or session_id[i] != session_id[i - 1]:
            s_pv = s_v = s_p2v = 0.0
        s_pv += tp[i] * v[i]; s_v += v[i]; s_p2v += tp[i] * tp[i] * v[i]
        if s_v > 0:
            vw[i] = s_pv / s_v; sd[i] = np.sqrt(max(s_p2v / s_v - vw[i] ** 2, 0.0))
        else:
            vw[i] = tp[i]; sd[i] = 0.0
    return vw, sd


def slope(x: np.ndarray, n: int) -> np.ndarray:
    """Pendiente simple: (x_t − x_{t−n}) / n; NaN al principio."""
    out = np.full_like(x, np.nan, dtype=float); out[n:] = (x[n:] - x[:-n]) / n
    return out


def relative_volume(vol_by_session: np.ndarray, lookback: int = 20) -> np.ndarray:
    """vol_by_session: matriz (sesiones × barras del día). Devuelve volumen / media de la MISMA barra en las
    `lookback` sesiones ANTERIORES (NaN si no hay suficientes)."""
    S, B = vol_by_session.shape; out = np.full((S, B), np.nan)
    for s in range(lookback, S):
        ref = np.nanmean(vol_by_session[s - lookback:s], axis=0)
        out[s] = vol_by_session[s] / np.where(ref > 0, ref, np.nan)
    return out


def body_strength(o, h, l, c):
    """Fuerza de la vela: cuerpo / rango (0-1) con signo de la dirección."""
    rng = np.maximum(h - l, 1e-12)
    return (c - o) / rng
