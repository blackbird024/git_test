"""Fase 3 · comprobación con datos reales: cuántas señales genera cada variante de ORB (SIN resultados: el motor
de backtest es la fase 6). Contexto por minuto: VWAP de sesión y σ, ATR(14) de 1 min, EMA20/50 de 5 min, volumen relativo."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.data.days import session_matrices
from src.indicators.core import atr, ema, relative_volume, session_vwap, slope
from src.strategies.orb import ORBParams, orb_signals

D = session_matrices(ROOT / "data/processed/NQ_1m.parquet")
dias = [d for d, x in D.items() if x["n"] >= 380]
V = np.array([np.nan_to_num(D[d]["m"][:, 4]) for d in dias])
RV = relative_volume(V, 20)
filas = []
for or_m in (5, 15, 30):
    for model in ("immediate", "retest"):
        p = ORBParams(or_minutes=or_m, tf=5, model=model)
        n = 0; largos = 0; dias_con = 0
        for j, d in enumerate(dias):
            m1 = D[d]["m"]
            if np.isnan(m1[:, 3]).any():
                m1 = pd.DataFrame(m1).ffill().to_numpy()
            h, l, c, v = m1[:, 1], m1[:, 2], m1[:, 3], m1[:, 4]
            vw, sd = session_vwap(h, l, c, v, np.zeros(390))
            ctx = {"vwap": vw, "vwap_sd": sd, "atr": atr(h, l, c, 14), "relvol": np.repeat(RV[j].reshape(-1), 1),
                   "vwap_slope": slope(vw, 15), "ema20": ema(c, 100), "ema50": ema(c, 250)}
            s = orb_signals(d, m1, p, ctx)
            n += len(s); largos += sum(x.direction == 1 for x in s); dias_con += bool(s)
        filas.append((f"ORB {or_m}m", model, n, round(100 * dias_con / len(dias), 1), round(100 * largos / max(n, 1), 1)))
t = pd.DataFrame(filas, columns=["variante", "entrada", "señales", "% días con señal", "% largos"])
print(f"sesiones RTH completas: {len(dias)}"); print(t.to_string(index=False))
(ROOT / "research/reports/fase3_conteo_senales.md").write_text(
    "# Fase 3 · señales ORB generadas (sin resultados)\n\nSesiones RTH completas: " + str(len(dias)) + "\n\n" + t.to_markdown(index=False) + "\n")
