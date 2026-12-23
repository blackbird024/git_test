"""Fase 9 · VWAP y régimen como FILTROS de la banda de ruido (σ hora, última 13:00, m = 1, 50/100, apertura siguiente).
Fijado antes: un filtro se adopta solo si mejora el PF frente a la base en 2018-22 Y en 2023-24 sin perder más del
40 % de las operaciones; después se mira 2025-26 una vez. Filtros: vwap, regimen_no_trade, regimen_contra, vol_baja,
regimen_a_favor."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from src.backtesting.adapters import FilteredNoise, NoiseStrategyGen
from src.backtesting.engine import EngineConfig, run
from src.backtesting.validation import pf
from src.data.days import session_matrices
from src.regime.features import build
from src.strategies.noise_band import NoiseParams
D = session_matrices(ROOT / "data/processed/NQ_1m.parquet"); F = build(D)
ENG = EngineConfig(fill="next_open"); P = NoiseParams(method="tod", last_entry=780)
def per(t):
    y = pd.to_datetime(t.session).dt.year
    return [round(pf(t[(y >= a) & (y <= b)].pnl.to_numpy()), 3) for a, b in ((2018, 2022), (2023, 2024), (2025, 2026))]
base = run({d: x for d, x in D.items() if d in F}, NoiseStrategyGen(P), ENG)   # mismas sesiones que los filtros
filas = [("sin filtro", len(base), *per(base), round(base.pnl.sum()), "—")]
b = per(base)
for f in ("vwap", "regimen_no_trade", "regimen_contra", "vol_baja", "regimen_a_favor"):
    t = run({d: x for d, x in D.items() if d in F}, FilteredNoise(F, f, P), ENG)
    p = per(t); ok = p[0] > b[0] and p[1] > b[1] and len(t) >= 0.6 * len(base)
    filas.append((f, len(t), *p, round(t.pnl.sum()), "✅ adoptable" if ok else "❌"))
    print(filas[-1], flush=True)
T = pd.DataFrame(filas, columns=["filtro", "ops", "PF 2018-22", "PF 2023-24", "PF 2025-26", "neto $", "criterio"])
(ROOT / "research/reports/fase9_filtros.md").write_text("# Fase 9 · filtros sobre la banda de ruido\n\n" + __doc__ + "\n\n" + T.to_markdown(index=False) + "\n")
print(T.to_string(index=False))
