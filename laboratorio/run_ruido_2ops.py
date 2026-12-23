"""Zona de ruido con MÁXIMO 2 ENTRADAS AL DÍA (petición del usuario, riesgo 0,5-1 % por operación). Fijado antes de mirar:
Variantes (stop 50 pts siempre): objetivo 100 / 150 / sin objetivo × filtro de fuerza (ninguno / el cierre debe superar
la banda en un 25 % más del ruido de esa hora). Selección: ganar en dev y val; se elige la de mayor total dev+val / |DD|.
La elegida se mide una vez en prueba y forward. Resultado en R (1 R = stop 50 pts + costes ya restados) y curva al 0,5 % y 1 %."""
import sys
from itertools import product
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
from data.loaders import sessions, bars5
COSTE = 1.75
PARTS = [("dev", "2018-01-01", "2021-12-31"), ("val", "2022-01-01", "2024-12-31"), ("test", "2025-01-01", "2026-10-02"), ("fwd", "2026-10-03", "2026-12-31")]

def dia(b, sigma, pc, tgt, extra, maxe=2):
    o = b[0, 0]; top, bot = max(o, pc), min(o, pc)
    ub, lb = top * (1 + sigma), bot * (1 - sigma)
    ue, le = top * (1 + sigma * (1 + extra)), bot * (1 - sigma * (1 + extra))
    tw = np.cumsum((b[:, 1] + b[:, 2] + b[:, 3]) / 3) / np.arange(1, 79)
    pos, ent, n, res = 0, 0.0, 0, []
    for k in range(78):
        if pos:
            sl = ent - pos * 50
            if (b[k, 2] <= sl) if pos == 1 else (b[k, 1] >= sl): res.append(-50 - COSTE); pos = 0
            elif tgt and ((b[k, 1] >= ent + tgt) if pos == 1 else (b[k, 2] <= ent - tgt)): res.append(tgt - COSTE); pos = 0
        end = 570 + 5 * (k + 1)
        if 600 <= end <= 930 and (end - 570) % 30 == 0:
            cl = b[k, 3]
            if (pos == 1 and cl < max(ub[k], tw[k])) or (pos == -1 and cl > min(lb[k], tw[k])):
                res.append(pos * (cl - ent) - COSTE); pos = 0
            if pos == 0 and n < maxe and (cl > ue[k] or cl < le[k]):
                pos = 1 if cl > ue[k] else -1; ent = cl; n += 1
        if end == 955 and pos:
            res.append(pos * (b[k, 3] - ent) - COSTE); pos = 0
    return res

def correr(tgt, extra, maxe=2):
    rows, hist, pc = [], [], None
    for s in S:
        b = bars5(s); full = len(b) == 78 and not np.isnan(b[:, 3]).any()
        if full and len(hist) >= 14 and pc is not None:
            rows += [(s.date, r / (50 + COSTE)) for r in dia(b, np.mean(hist[-14:], axis=0), pc, tgt, extra, maxe)]
        if full: hist.append(np.abs(b[:, 3] / b[0, 0] - 1))
        last = b[~np.isnan(b[:, 3])]; pc = last[-1, 3] if len(last) else pc
    return pd.DataFrame(rows, columns=["date", "R"])

def curva(R, riesgo):
    cap = pk = 1.0; dd = 0
    for r in R: cap *= 1 + riesgo * r; pk = max(pk, cap); dd = min(dd, cap / pk - 1)
    return cap, dd

S = [s for s in sessions() if s.date.year >= 2018]
filas = []
for tgt, extra in product((100, 150, None), (0.0, 0.25)):
    d = correr(tgt, extra); x = d.R.to_numpy()
    per = {p: d[(d.date >= a) & (d.date <= b_)].R for p, a, b_ in PARTS}
    dv = d[d.date <= "2024-12-31"].R.to_numpy(); eq = np.cumsum(dv); ddv = (eq - np.maximum.accumulate(np.maximum(eq, 0))).min()
    filas.append(dict(var=f"obj {tgt or 'no'} · filtro {extra}", **{p: round(v.mean(), 3) for p, v in per.items()},
                      n_val=len(per["val"]), score=dv.sum() / abs(ddv), pasa=per["dev"].mean() > 0 and per["val"].mean() > 0, d=d))
    print(filas[-1]["var"], "| R/op", {p: round(v.mean(), 3) for p, v in per.items()}, "| ops/año", round(len(d) / 9), "| acierto", round(100 * (x > 0).mean()), "% | score", round(filas[-1]["score"], 2), flush=True)
t = pd.DataFrame(filas)
el = t[t.pasa].sort_values("score", ascending=False).iloc[0]
print("\nELEGIDA:", el["var"])
base = correr(100, 0.0, 99)
for nombre, d in (("ELEGIDA " + el["var"], el["d"]), ("SIN LÍMITE (actual)", base)):
    x = d.R.to_numpy(); yr = d.groupby(d.date.dt.year).R.sum()
    print(nombre, "| R/op", round(x.mean(), 3), "| R/año", round(x.sum() / 9, 1), "| años+", (yr > 0).sum(), "/9")
    for rk in (0.005, 0.01):
        cap, dd = curva(x, rk)
        print(f"    riesgo {rk*100:.1f} %: x{cap:.2f} en 9 años ({100*(cap**(1/9)-1):.1f} %/año), peor caída {100*dd:.1f} %")
