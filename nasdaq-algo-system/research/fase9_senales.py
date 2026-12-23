"""Fase 9 · de punta a punta: banda de ruido (σ hora, última 13:00) → régimen → tamaño con RiskManager → señal.
La calidad por régimen se calibra con las operaciones de 2025-26 (no usadas para elegir parámetros)."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from src.backtesting.adapters import NoiseStrategyGen
from src.backtesting.engine import EngineConfig, run
from src.data.days import session_matrices
from src.regime.features import build
from src.risk.manager import RiskLimits, RiskManager
from src.signals.generator import build_signal, calibrate_quality
from src.strategies.noise_band import NoiseParams
D = session_matrices(ROOT / "data/processed/NQ_1m.parquet"); F = build(D)
t = run({d: x for d, x in D.items() if d in F}, NoiseStrategyGen(NoiseParams(method="tod", last_entry=780)), EngineConfig(fill="next_open"))
t["regimen"] = [F[d]["regime"]["direccion"][i // 5] for d, i in zip(t.session, t.bar_in)]
q = calibrate_quality(t[pd.to_datetime(t.session) >= "2025-01-01"])
ult = max(t.session); rm = RiskManager(RiskLimits(), equity=50_000)
txt = ["# Fase 9 · señales de ejemplo (última sesión con datos: " + str(ult.date()) + ")", "", "Calidad por régimen (2025-26):", ""]
txt += [f"- {k}: {v}" for k, v in q.items()] + [""]
for r in t[t.session == ult].itertuples():
    i = r.bar_in - 1                                     # decisión al cierre de la vela anterior (llenado a la apertura)
    ts = (pd.Timestamp(ult).tz_localize("America/New_York") + pd.Timedelta(minutes=570 + i + 1)).strftime("%Y-%m-%d %H:%M")
    n = rm.size(r.entry, r.stop)
    s = build_signal("MNQ", ts, r.dir, "NOISE BAND MOMENTUM", r.entry, r.stop, r.target, r.regimen,
                     ["Cierre de 5 min fuera de la banda de ruido", "Revisión de media hora"],
                     "Cierre de 5 min de vuelta dentro de la zona o al otro lado de la media del día", n, rm.risk_usd(r.entry, r.stop, n), q)
    txt += ["```", s.alert_text(), "```", f"Resultado real en el backtest: {r.reason}, {r.pnl:+.0f} $ con 1 MNQ", ""]
out = "\n".join(txt); print(out); (ROOT / "research/reports/fase9_senales.md").write_text(out + "\n")
