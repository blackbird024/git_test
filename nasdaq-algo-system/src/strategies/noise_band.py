"""Estrategia B · momentum con banda de ruido (Zarattini, Aziz y Barbon 2024, generalizada y configurable).

Banda en el minuto t de la sesión:  ancla_sup = máx(apertura, cierre de ayer), ancla_inf = mín(...)
    superior = ancla_sup · (1 + m · σ_t),   inferior = ancla_inf · (1 − m · σ_t)
Métodos para σ_t (todos con información anterior a la sesión, salvo el tiempo transcurrido t):
  "tod"   media de |cierre_t / apertura − 1| a la MISMA hora en las N sesiones anteriores (el original);
  "atr"   ATR diario de N sesiones / apertura × sqrt(t / 390);
  "rv"    desviación de los rendimientos diarios de N sesiones × sqrt(t / 390).
Decisiones solo en las revisiones (cada `step` min desde 10:00 ET) con el cierre de la vela de 5 min:
  entrada si el cierre está fuera de la banda (+ filtros opcionales); salida si vuelve a la zona o cruza la
  referencia (media del día o VWAP), además del stop/objetivo y el cierre que gestiona el motor.
Filtros opcionales: volatilidad mínima (σ al cierre por debajo de un percentil de su historia → NO TRADE),
no perseguir (cierre más allá de la banda en más de `max_ext` veces la anchura ancla→banda → NO TRADE),
confirmación con el VWAP y volumen relativo mínimo.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass
class NoiseParams:
    method: str = "tod"
    lookback: int = 14
    mult: float = 1.0
    step: int = 30
    first_check: int = 600          # 10:00 ET (minutos desde medianoche)
    last_entry: int = 930           # 15:30 ET
    exit_ref: str = "mean"          # "mean" (media de hlc3 del día) | "vwap" | "none"
    exit_on_band: bool = True
    min_vol_pct: float | None = None
    max_ext: float | None = None
    vwap_confirm: bool = False
    min_relvol: float | None = None


def sigma_curve(method: str, hist_abs_moves: np.ndarray | None, daily_atr_frac: float | None,
                daily_rv: float | None, n_min: int = 390) -> np.ndarray:
    """Curva σ_t para cada minuto de la sesión (índice 0 = minuto 09:30-09:31)."""
    t = np.arange(1, n_min + 1)
    if method == "tod":
        return np.nanmean(hist_abs_moves, axis=0)
    if method == "atr":
        return daily_atr_frac * np.sqrt(t / n_min)
    if method == "rv":
        return daily_rv * np.sqrt(t / n_min)
    raise ValueError(method)


def bands(open_px: float, prev_close: float, sig: np.ndarray, mult: float):
    up = max(open_px, prev_close) * (1 + mult * sig)
    dn = min(open_px, prev_close) * (1 - mult * sig)
    return up, dn


def checkpoint_minutes(p: NoiseParams) -> list[int]:
    """Minutos (desde 09:30) en los que CIERRA la vela que decide: p. ej. 10:00 → 29 (la vela 09:59-10:00)."""
    return [m - 570 - 1 for m in range(p.first_check, 931, p.step)]


def decide(i: int, pos: int, close: float, up: float, dn: float, ref: float | None, p: NoiseParams,
           sig_close_pct: float | None = None, vwap: float | None = None, relvol: float | None = None):
    """Decisión en una revisión (i = minuto de cierre). Devuelve ("exit", None), ("enter", ±1) o (None, None)."""
    if pos == 1 and p.exit_on_band and (close < up or (ref is not None and close < ref)):
        return "exit", None
    if pos == -1 and p.exit_on_band and (close > dn or (ref is not None and close > ref)):
        return "exit", None
    if pos != 0 or 570 + i + 1 > p.last_entry:
        return None, None
    d = 1 if close > up else -1 if close < dn else 0
    if not d:
        return None, None
    if p.min_vol_pct is not None and sig_close_pct is not None and sig_close_pct < p.min_vol_pct:
        return None, None
    if p.max_ext is not None:
        anc_w = (up - dn) / 2
        if (close - up if d == 1 else dn - close) > p.max_ext * max(anc_w, 1e-12):
            return None, None
    if p.vwap_confirm and vwap is not None and (close - vwap) * d <= 0:
        return None, None
    if p.min_relvol is not None and relvol is not None and relvol < p.min_relvol:
        return None, None
    return "enter", d
