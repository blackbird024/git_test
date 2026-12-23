"""Estrategia C · VWAP como CONTEXTO (no como entrada). Todo causal: el valor en la vela k usa velas ≤ k.

Por vela (de cualquier marco) dentro de la sesión:
  vwap, sd (σ ponderada por volumen), dist_sd = (cierre − vwap)/sd, pendiente del VWAP en `slope_n` velas,
  aceptación: `accept_n` cierres seguidos por encima (+1) / por debajo (−1) del VWAP (0 si no),
  recuperación (reclaim): cierre por encima tras ≥ `accept_n` cierres por debajo (+1; −1 al revés),
  rechazo: la vela toca el VWAP desde un lado y cierra de nuevo en ese lado alejándose (+1 rechazo alcista).
Interpretaciones (se prueban por separado en la fase 7):
  - tendencia: solo largos si aceptación = +1 y pendiente > 0; solo cortos al revés;
  - reversión: largos si dist_sd < −k, cortos si dist_sd > +k (k = 2 por defecto).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from src.indicators.core import session_vwap


@dataclass
class VWAPParams:
    slope_n: int = 6
    accept_n: int = 3
    revert_k: float = 2.0


def vwap_context(h, l, c, v, p: VWAPParams = VWAPParams()) -> dict:
    n = len(c)
    vw, sd = session_vwap(h, l, c, v, np.zeros(n))
    dist = np.where(sd > 0, (c - vw) / np.where(sd > 0, sd, 1), 0.0)
    slope = np.full(n, np.nan); slope[p.slope_n:] = (vw[p.slope_n:] - vw[:-p.slope_n]) / p.slope_n
    above = (c > vw).astype(int) - (c < vw).astype(int)
    accept = np.zeros(n, int); reclaim = np.zeros(n, int); reject = np.zeros(n, int)
    run = 0
    for k in range(n):
        prev_run = run
        run = run + 1 if above[k] > 0 and run >= 0 else run - 1 if above[k] < 0 and run <= 0 else above[k]
        if run >= p.accept_n: accept[k] = 1
        elif run <= -p.accept_n: accept[k] = -1
        if above[k] > 0 and prev_run <= -p.accept_n: reclaim[k] = 1
        if above[k] < 0 and prev_run >= p.accept_n: reclaim[k] = -1
        if k > 0:
            if c[k - 1] > vw[k - 1] and l[k] <= vw[k] < c[k]: reject[k] = 1
            if c[k - 1] < vw[k - 1] and h[k] >= vw[k] > c[k]: reject[k] = -1
    return {"vwap": vw, "sd": sd, "dist_sd": dist, "slope": slope, "accept": accept, "reclaim": reclaim, "reject": reject}


def trend_filter(ctx: dict, k: int, direction: int) -> bool:
    s = ctx["slope"][k]
    return ctx["accept"][k] == direction and not np.isnan(s) and np.sign(s) == direction


def reversion_signal(ctx: dict, k: int, p: VWAPParams = VWAPParams()) -> int:
    d = ctx["dist_sd"][k]
    return 1 if d < -p.revert_k else -1 if d > p.revert_k else 0
