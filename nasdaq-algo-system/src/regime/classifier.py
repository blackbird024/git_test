"""Clasificador de régimen por reglas, sin información futura. Trabaja con velas de 5 min de la sesión y con
estadísticas de sesiones ANTERIORES (percentiles e intervalos de referencia).

Salida por vela k: régimen direccional (TENDENCIA_ALCISTA, TENDENCIA_BAJISTA, RANGO), etiqueta de volatilidad
(VOL_ALTA, VOL_BAJA, VOL_NORMAL), INESTABLE (posible noticia) y NO_TRADE (inestable, o datos insuficientes).
Reglas (umbrales configurables):
  INESTABLE  : |rendimiento de la vela| > shock_mult × mediana histórica de |rendimiento| a esa misma hora,
               o volumen relativo > shock_relvol; dura `shock_cooldown` velas.
  VOL_ALTA/BAJA: volatilidad realizada de las últimas `rv_n` velas por encima del percentil `vol_hi` / por debajo
               de `vol_lo` de la distribución de sesiones anteriores a esa hora.
  TENDENCIA  : ADX(14, 5 min) > adx_min, EMA20 vs EMA50 (5 min) en el mismo sentido que la pendiente del VWAP y el
               cierre al mismo lado del VWAP. Si no se cumple → RANGO.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass
class RegimeParams:
    adx_min: float = 20.0
    rv_n: int = 6
    vol_hi: float = 80.0
    vol_lo: float = 20.0
    shock_mult: float = 4.0
    shock_relvol: float = 3.0
    shock_cooldown: int = 3


def realized_vol(c: np.ndarray, n: int) -> np.ndarray:
    r = np.r_[np.nan, np.diff(np.log(c))]
    out = np.full(len(c), np.nan)
    for k in range(n, len(c)):
        out[k] = np.nanstd(r[k - n + 1:k + 1])
    return out


def classify(c, adx, ema20, ema50, vwap, vwap_slope, rv, ret_abs, relvol,
             rv_hist: np.ndarray, ret_abs_med_hist: np.ndarray, p: RegimeParams = RegimeParams()):
    """Todos los arrays son de la sesión (una entrada por vela de 5 min) salvo:
    rv_hist: (sesiones anteriores × velas) volatilidad realizada histórica a cada hora;
    ret_abs_med_hist: (velas,) mediana histórica de |rendimiento| a cada hora."""
    n = len(c)
    direc = np.array(["RANGO"] * n, dtype=object)
    vol = np.array(["VOL_NORMAL"] * n, dtype=object)
    inest = np.zeros(n, bool); no_trade = np.zeros(n, bool)
    cool = 0
    for k in range(n):
        shock = (ret_abs_med_hist[k] > 0 and ret_abs[k] > p.shock_mult * ret_abs_med_hist[k]) or \
                (relvol is not None and not np.isnan(relvol[k]) and relvol[k] > p.shock_relvol)
        cool = p.shock_cooldown if shock else max(cool - 1, 0)
        inest[k] = shock or cool > 0
        if not np.isnan(rv[k]) and rv_hist.shape[0] >= 20:
            ref = rv_hist[:, k]; ref = ref[~np.isnan(ref)]
            if len(ref) >= 20:
                pct = 100.0 * (ref < rv[k]).mean()
                vol[k] = "VOL_ALTA" if pct > p.vol_hi else "VOL_BAJA" if pct < p.vol_lo else "VOL_NORMAL"
        s = vwap_slope[k]
        if not np.isnan(adx[k]) and adx[k] > p.adx_min and not np.isnan(s):
            if ema20[k] > ema50[k] and s > 0 and c[k] > vwap[k]:
                direc[k] = "TENDENCIA_ALCISTA"
            elif ema20[k] < ema50[k] and s < 0 and c[k] < vwap[k]:
                direc[k] = "TENDENCIA_BAJISTA"
        no_trade[k] = inest[k] or np.isnan(rv[k]) or np.isnan(s)
    return {"direccion": direc, "volatilidad": vol, "inestable": inest, "no_trade": no_trade}
