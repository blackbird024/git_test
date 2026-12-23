"""Herramientas de validación: walk-forward anclado, bootstrap/Monte Carlo y estrés de costes."""
from __future__ import annotations

import numpy as np
import pandas as pd


def pf(p: np.ndarray) -> float:
    g, l = p[p > 0].sum(), -p[p <= 0].sum()
    return float(g / l) if l > 0 else np.inf


def walk_forward(trades: dict[str, pd.DataFrame], test_years: list[int], min_train_trades: int = 200):
    """Walk-forward anclado: para cada año de prueba elige la variante con mejor PF en TODOS los años anteriores
    (solo pasado) y opera ese año con ella. Devuelve (operaciones fuera de muestra concatenadas, elecciones)."""
    out, elec = [], []
    for y in test_years:
        best, best_pf = None, -1
        for name, t in trades.items():
            yrs = pd.to_datetime(t.session).dt.year
            tr = t[yrs < y].pnl.to_numpy()
            if len(tr) < min_train_trades:
                continue
            v = pf(tr)
            if v > best_pf:
                best, best_pf = name, v
        t = trades[best]; yrs = pd.to_datetime(t.session).dt.year
        out.append(t[yrs == y].assign(variante=best)); elec.append((y, best, round(best_pf, 3)))
    return pd.concat(out), elec


def block_bootstrap_daily(daily: np.ndarray, n_sim: int = 5000, block: int = 20, horizon: int | None = None, seed: int = 7):
    """Remuestrea bloques de días consecutivos. Devuelve arrays de beneficio total y peor caída por simulación."""
    rng = np.random.default_rng(seed); n = len(daily); H = horizon or n
    tot = np.empty(n_sim); dd = np.empty(n_sim)
    for s in range(n_sim):
        starts = rng.integers(0, n - block, int(np.ceil(H / block)))
        x = np.concatenate([daily[a:a + block] for a in starts])[:H]
        eq = np.cumsum(x); tot[s] = eq[-1]; dd[s] = (eq - np.maximum.accumulate(np.maximum(eq, 0))).min()
    return tot, dd


def bootstrap_pf_ci(p: np.ndarray, n_sim: int = 5000, seed: int = 7):
    rng = np.random.default_rng(seed)
    v = np.array([pf(rng.choice(p, len(p))) for _ in range(n_sim)])
    return np.percentile(v, [2.5, 50, 97.5])


def stress_costs(t: pd.DataFrame, extra_ticks_per_side: float, tick_value: float = 0.5, extra_comm_per_side: float = 0.0):
    """Coste adicional por operación = 2 lados × (ticks extra × valor del tick + comisión extra) × contratos.
    Aproximación: no cambia qué operaciones tocan stop u objetivo."""
    return t.pnl - 2 * (extra_ticks_per_side * tick_value + extra_comm_per_side) * t.qty
