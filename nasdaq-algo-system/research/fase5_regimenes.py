"""Fase 5 · distribución de regímenes en NQ 2018-2026 (velas de 5 min 09:30-12:00 ET). Descriptivo, sin resultados."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from src.data.days import session_matrices
from src.regime.features import build
F = build(session_matrices(ROOT / "data/processed/NQ_1m.parquet"))
rows = []
for d, x in F.items():
    r = x["regime"]
    for k in range(6, 30):                         # 10:00-12:00 ET
        rows.append((d.year, r["direccion"][k], r["volatilidad"][k], r["inestable"][k], r["no_trade"][k]))
t = pd.DataFrame(rows, columns=["año", "direccion", "vol", "inestable", "no_trade"])
res = ["# Fase 5 · regímenes 10:00-12:00 ET (velas de 5 min)", f"Sesiones clasificadas: {len(F)}", ""]
res.append((100 * t.direccion.value_counts(normalize=True)).round(1).to_frame("% velas").to_markdown())
res.append(""); res.append((100 * t.vol.value_counts(normalize=True)).round(1).to_frame("% velas").to_markdown())
res.append(""); res.append(f"INESTABLE: {100 * t.inestable.mean():.1f} % · NO_TRADE: {100 * t.no_trade.mean():.1f} %")
res.append(""); res.append((100 * pd.crosstab(t.año, t.direccion, normalize="index")).round(1).to_markdown())
txt = "\n".join(res); print(txt)
(ROOT / "research/reports/fase5_regimenes.md").write_text(txt + "\n")
