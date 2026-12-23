"""Métricas de rendimiento a partir de la tabla de operaciones del motor."""
from __future__ import annotations

import numpy as np
import pandas as pd


def max_drawdown(pnl: np.ndarray) -> float:
    eq = np.cumsum(pnl); return float((eq - np.maximum.accumulate(np.maximum(eq, 0))).min()) if len(eq) else 0.0


def max_consec_losses(pnl: np.ndarray) -> int:
    best = run = 0
    for x in pnl:
        run = run + 1 if x <= 0 else 0; best = max(best, run)
    return best


def summary(t: pd.DataFrame, sessions_total: int | None = None, all_sessions=None) -> dict:
    """all_sessions: lista de todas las sesiones operables (los días sin operaciones cuentan como 0 en Sharpe/Sortino)."""
    if t.empty:
        return {"trades": 0}
    p = t.pnl.to_numpy(); win = p[p > 0]; loss = p[p <= 0]
    daily = t.groupby("session").pnl.sum()
    if all_sessions is not None:
        daily = daily.reindex(pd.Index(list(all_sessions)), fill_value=0.0)
        sessions_total = len(daily)
    dd = max_drawdown(p)
    sd = daily.std(); dsd = daily[daily < 0].std()
    return {
        "trades": int(len(p)), "net": float(p.sum()), "gross_profit": float(win.sum()), "gross_loss": float(loss.sum()),
        "profit_factor": float(win.sum() / -loss.sum()) if loss.sum() < 0 else np.inf,
        "win_rate": float(100 * len(win) / len(p)), "avg_win": float(win.mean()) if len(win) else 0.0,
        "avg_loss": float(loss.mean()) if len(loss) else 0.0, "expectancy": float(p.mean()),
        "avg_R": float(t.R.mean()), "max_dd": dd, "recovery_factor": float(p.sum() / -dd) if dd < 0 else np.inf,
        "sharpe": float(daily.mean() / sd * np.sqrt(252)) if sd > 0 else np.nan,
        "sortino": float(daily.mean() / dsd * np.sqrt(252)) if dsd and dsd > 0 else np.nan,
        "max_consec_losses": max_consec_losses(p),
        "trades_per_day": float(len(p) / (sessions_total or t.session.nunique())),
    }


def breakdowns(t: pd.DataFrame) -> dict:
    s = pd.to_datetime(t.session)
    return {
        "mensual": t.groupby(s.dt.to_period("M")).pnl.sum(),
        "anual": t.groupby(s.dt.year).pnl.agg(["sum", "count"]),
        "dia_semana": t.groupby(s.dt.day_name()).pnl.agg(["sum", "count", "mean"]),
        "hora_entrada_ET": t.groupby((570 + t.bar_in + 1) // 60).pnl.agg(["sum", "count", "mean"]),
        "largo_corto": t.groupby("dir").pnl.agg(["sum", "count", "mean"]),
    }
