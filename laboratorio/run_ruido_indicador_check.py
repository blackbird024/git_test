"""Comprobación del INDICADOR en vivo (tradingview/RuidoNY_Indicador.pine) frente al laboratorio.
El indicador entra al CIERRE de la vela de decisión (no en la apertura de la siguiente), vigila stop/objetivo con el
máximo/mínimo de las velas de 5 min siguientes (stop primero si tocan los dos) y cierra al cierre de la vela de 15:50-15:55.
Aquí se replica esa lógica en Python con 1,75 pts de coste por operación (2 ticks/lado + 1,50 $)."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
from data.loaders import sessions, bars5
from run_ruido_mejoras import dd, racha
COSTE = 1.75
PARTS = [("dev", "2018-01-01", "2021-12-31"), ("val", "2022-01-01", "2024-12-31"), ("test", "2025-01-01", "2026-10-02"), ("fwd", "2026-10-03", "2026-12-31")]

def dia(b, sigma, pc):
    o = b[0, 0]; ub, lb = max(o, pc) * (1 + sigma), min(o, pc) * (1 - sigma)
    tw = np.cumsum((b[:, 1] + b[:, 2] + b[:, 3]) / 3) / np.arange(1, 79)
    pos, ent, res = 0, 0.0, []
    for k in range(78):
        if pos:
            sl, tp = ent - pos * 50, ent + pos * 100
            if (b[k, 2] <= sl) if pos == 1 else (b[k, 1] >= sl): res.append(-50 - COSTE); pos = 0
            elif (b[k, 1] >= tp) if pos == 1 else (b[k, 2] <= tp): res.append(100 - COSTE); pos = 0
        end = 570 + 5 * (k + 1)
        if 600 <= end <= 930 and (end - 570) % 30 == 0:
            cl = b[k, 3]
            if (pos == 1 and cl < max(ub[k], tw[k])) or (pos == -1 and cl > min(lb[k], tw[k])):
                res.append(pos * (cl - ent) - COSTE); pos = 0
            if pos == 0 and (cl > ub[k] or cl < lb[k]):
                pos = 1 if cl > ub[k] else -1; ent = cl
        if end == 955 and pos:
            res.append(pos * (b[k, 3] - ent) - COSTE); pos = 0
    return res

rows, hist, pc = [], [], None
for s in [s for s in sessions() if s.date.year >= 2018]:
    b = bars5(s); full = len(b) == 78 and not np.isnan(b[:, 3]).any()
    if full and len(hist) >= 14 and pc is not None:
        rows += [(s.date, r * 2.0) for r in dia(b, np.mean(hist[-14:], axis=0), pc)]
    if full: hist.append(np.abs(b[:, 3] / b[0, 0] - 1))
    last = b[~np.isnan(b[:, 3])]; pc = last[-1, 3] if len(last) else pc
d = pd.DataFrame(rows, columns=["date", "net"]); x = d.net.to_numpy()
print("INDICADOR (1 MNQ) | " + " ".join(f"{p} {d[(d.date>=a)&(d.date<=b_)].net.mean():+.2f} ({((d.date>=a)&(d.date<=b_)).sum()})" for p, a, b_ in PARTS),
      f"| acierto {100*(x>0).mean():.0f}% | total {x.sum():.0f} DD {dd(x):.0f} racha {racha(x)} | años+ {(d.groupby(d.date.dt.year).net.sum()>0).sum()}/9")
