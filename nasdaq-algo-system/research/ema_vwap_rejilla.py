"""Cruce EMA + VWAP (petición del usuario). Rejilla FIJADA ANTES de mirar (24 variantes, velas de 5 min,
entradas 10:00-12:00 ET, máx. 3 operaciones/día, 1 MNQ, llenado a la apertura siguiente, 2 ticks/lado + 0,75 $/lado):
  EMA rápida/lenta ∈ {(9,21), (5,21), (9,34), (13,34)} × filtro VWAP ∈ {no, lado del VWAP, lado + pendiente}
  × salida ∈ {stop 1,5 ATR + objetivo 2R + cruce contrario, stop 1,5 ATR + cruce contrario sin objetivo}.
Criterio: PF > 1 en 2018-19, 2020-22 y 2023-24; walk-forward anclado 2020-2026 (cada año la variante de mejor PF
en los años anteriores) con PF > 1,10 fuera de muestra."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from src.backtesting.adapters import EMAVWAPStrategy
from src.backtesting.engine import EngineConfig, RiskConfig, run
from src.backtesting.validation import pf, walk_forward
from src.data.days import session_matrices
from src.strategies.ema_vwap import EMAVWAPParams, precompute
D = session_matrices(ROOT / "data/processed/NQ_1m.parquet")
ENG = EngineConfig(fill="next_open"); RISK = RiskConfig(max_trades_day=3)
PER = [(2018, 2019), (2020, 2022), (2023, 2024), (2025, 2026)]
trades, filas = {}, []
for f, s in ((9, 21), (5, 21), (9, 34), (13, 34)):
    for vf, vs, etq in ((False, False, "sin VWAP"), (True, False, "lado VWAP"), (True, True, "lado+pendiente VWAP")):
        for tr, et2 in ((2.0, "2R"), (None, "sin objetivo")):
            p = EMAVWAPParams(fast=f, slow=s, vwap_filter=vf, vwap_slope=vs, stop_mode="atr", stop_atr=1.5, target_r=tr)
            pre = precompute(D, p)
            t = run(D, EMAVWAPStrategy(pre, p), ENG, RISK)
            name = f"EMA {f}/{s} · {etq} · {et2}"; trades[name] = t
            y = pd.to_datetime(t.session).dt.year
            pfs = [round(pf(t[(y >= a) & (y <= b)].pnl.to_numpy()), 2) for a, b in PER]
            filas.append([name, len(t)] + pfs + [round(pf(t.pnl.to_numpy()), 2), round(t.pnl.sum()), round(100 * (t.pnl > 0).mean(), 1),
                         "✅" if all(x > 1 for x in pfs[:3]) else "❌"])
            print(filas[-1], flush=True)
T = pd.DataFrame(filas, columns=["variante", "ops", "PF 18-19", "PF 20-22", "PF 23-24", "PF 25-26", "PF total", "neto $", "acierto %", "pasa desarrollo"])
oos, elec = walk_forward(trades, list(range(2020, 2027)))
p = oos.pnl.to_numpy()
txt = ["# Cruce EMA + VWAP (parametrizable)", "", __doc__, "", T.to_markdown(index=False), "",
       "## Walk-forward anclado", "", pd.DataFrame(elec, columns=["año", "variante elegida", "PF entrenamiento"]).to_markdown(index=False), "",
       f"**Fuera de muestra 2020-2026: {len(p)} ops, PF {pf(p):.3f}, neto {p.sum():+.0f} $**"]
(ROOT / "research/reports/ema_vwap.md").write_text("\n".join(txt) + "\n"); print("\n".join(txt[-6:]))
