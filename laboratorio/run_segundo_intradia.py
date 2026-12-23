"""Búsqueda de un SEGUNDO sistema intradía para combinar con la zona de ruido (petición del usuario). Fijado antes de mirar:
H1 «Reversión dentro de la zona»: la zona de ruido dice que dentro de la banda el movimiento es ruido → debería volver.
   En cada revisión de media hora 10:00-15:00 ET, si el cierre está DENTRO de la banda pero en su tramo exterior
   (más allá de f·(banda − apertura) desde la apertura, f = 0,75 o 0,5) → entrada en contra; objetivo = apertura del día;
   stop 50 pts; sale si en una revisión el cierre queda fuera de la banda; cierre 15:55. 1 MNQ, coste 1,75 pts.
H2 «Diferencial NQ/ES»: los dos índices se mueven juntos; si en el día NQ se adelanta a ES más de lo normal, el diferencial
   tiende a cerrarse. s = rend. NQ desde 9:30 − rend. ES desde 9:30; umbral = k × desviación media de |s| a esa hora en los
   últimos 14 días (k = 2 o 1,5). En revisiones 10:00-15:30: s > umbral → vende 1 MNQ y compra MES en igual nominal
   (redondeado, normalmente 2); s < −umbral → al revés. Sale cuando s cruza 0, o a las 15:55. Costes de las dos patas.
Regla: dev > 0 y val > 0 (n_val >= 30) → se mira prueba y forward. Se mide también la correlación diaria con la zona de ruido."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
import data.loaders as L
from run_ruido_mejoras import dd, racha
COSTE = 1.75
PARTS = [("dev", "2018-01-01", "2021-12-31"), ("val", "2022-01-01", "2024-12-31"), ("test", "2025-01-01", "2026-10-02"), ("fwd", "2026-10-03", "2026-12-31")]
SN = [s for s in L.sessions() if s.date.year >= 2018]

def zona(b, sigma, pc):
    o = b[0, 0]; ub, lb = max(o, pc) * (1 + sigma), min(o, pc) * (1 - sigma)
    tw = np.cumsum((b[:, 1] + b[:, 2] + b[:, 3]) / 3) / np.arange(1, 79); pos, ent, r = 0, 0.0, 0.0
    for k in range(78):
        if pos:
            if (b[k, 2] <= ent - 50) if pos == 1 else (b[k, 1] >= ent + 50): r += -50 - COSTE; pos = 0
            elif (b[k, 1] >= ent + 100) if pos == 1 else (b[k, 2] <= ent - 100): r += 100 - COSTE; pos = 0
        end = 570 + 5 * (k + 1)
        if 600 <= end <= 930 and (end - 570) % 30 == 0:
            cl = b[k, 3]
            if (pos == 1 and cl < max(ub[k], tw[k])) or (pos == -1 and cl > min(lb[k], tw[k])): r += pos * (cl - ent) - COSTE; pos = 0
            if pos == 0 and (cl > ub[k] or cl < lb[k]): pos = 1 if cl > ub[k] else -1; ent = cl
        if end == 955 and pos: r += pos * (b[k, 3] - ent) - COSTE; pos = 0
    return r

def h1(b, sigma, pc, f):
    o = b[0, 0]; ub, lb = max(o, pc) * (1 + sigma), min(o, pc) * (1 - sigma); pos, ent, res = 0, 0.0, []
    for k in range(78):
        if pos:
            if (b[k, 2] <= ent - 50) if pos == 1 else (b[k, 1] >= ent + 50): res.append(-50 - COSTE); pos = 0
            elif (b[k, 1] >= o) if pos == 1 else (b[k, 2] <= o): res.append(abs(o - ent) - COSTE); pos = 0
        end = 570 + 5 * (k + 1)
        if 600 <= end <= 900 and (end - 570) % 30 == 0:
            cl = b[k, 3]
            if pos and (cl > ub[k] or cl < lb[k]): res.append(pos * (cl - ent) - COSTE); pos = 0
            if pos == 0 and lb[k] <= cl <= ub[k]:
                if cl > o + f * (ub[k] - o) and cl - o > 10: pos = -1; ent = cl
                elif cl < o - f * (o - lb[k]) and o - cl > 10: pos = 1; ent = cl
        if end == 955 and pos: res.append(pos * (b[k, 3] - ent) - COSTE); pos = 0
    return res

def per_tabla(nom, rows):
    d = pd.DataFrame(rows, columns=["date", "net"]); x = d.net.to_numpy()
    per = {p: d[(d.date >= a) & (d.date <= b)].net for p, a, b in PARTS}
    pasa = per["dev"].mean() > 0 and per["val"].mean() > 0 and len(per["val"]) >= 30
    print(f"{'✅' if pasa else '❌'} {nom:46s} | " + " ".join(f"{p} {v.mean():+.2f}$ ({len(v)})" for p, v in per.items()) +
          f" | total {x.sum():+.0f} DD {dd(x):.0f} racha {racha(x)} acierto {100*(x>0).mean():.0f}% años+ {(d.groupby(d.date.dt.year).net.sum()>0).sum()}/9", flush=True)
    return d.groupby("date").net.sum()

# zona de ruido (A) y H1
A = {}; H1 = {0.75: [], 0.5: []}; hist = []; pc = None; b5 = {}
for s in SN:
    b = L.bars5(s); full = len(b) == 78 and not np.isnan(b[:, 3]).any()
    if full: b5[pd.Timestamp(s.date)] = b
    if full and len(hist) >= 14 and pc is not None:
        sg = np.mean(hist[-14:], axis=0); A[pd.Timestamp(s.date)] = zona(b, sg, pc) * 2
        for f in H1: H1[f] += [(pd.Timestamp(s.date), r * 2) for r in h1(b, sg, pc, f)]
    if full: hist.append(np.abs(b[:, 3] / b[0, 0] - 1))
    last = b[~np.isnan(b[:, 3])]; pc = last[-1, 3] if len(last) else pc
A = pd.Series(A)
res = {}
for f in H1: res[f"H1 reversión dentro de la zona f={f}"] = per_tabla(f"H1 reversión dentro de la zona f={f}", H1[f])

# H2: diferencial NQ/ES
import run_ruido_es as RE
SE = {pd.Timestamp(s.date): s for s in RE.es_sessions() if s.date.year >= 2018}
E5 = {d: L.bars5(s) for d, s in SE.items()}
for kf in (2.0, 1.5):
    rows = []; hs = []
    for d, bn in b5.items():
        be = E5.get(d)
        if be is None or len(be) != 78 or np.isnan(be[:, 3]).any(): continue
        sp = (bn[:, 3] / bn[0, 0] - 1) - (be[:, 3] / be[0, 0] - 1)
        if len(hs) >= 14:
            thr = kf * np.mean(hs[-14:], axis=0)
            nmes = max(1, round(2 * bn[0, 0] / (5 * be[0, 0])))
            pos, eN, eE, r = 0, 0, 0, None
            for k in range(78):
                end = 570 + 5 * (k + 1)
                if pos and ((pos == -1 and sp[k] <= 0) or (pos == 1 and sp[k] >= 0) or end == 955):
                    pnl = pos * (bn[k, 3] - eN) * 2 - pos * (be[k, 3] - eE) * 5 * nmes - COSTE * 2 - (1.75 * 5 * nmes / 1)  # MES: 2 ticks/lado + comisión ≈ 1,75 pts×... aprox
                    rows.append((d, pnl)); pos = 0
                if pos == 0 and 600 <= end <= 930 and (end - 570) % 30 == 0:
                    if sp[k] > thr[k]: pos, eN, eE = -1, bn[k, 3], be[k, 3]
                    elif sp[k] < -thr[k]: pos, eN, eE = 1, bn[k, 3], be[k, 3]
        hs.append(np.abs(sp))
    res[f"H2 diferencial NQ/ES k={kf}"] = per_tabla(f"H2 diferencial NQ/ES k={kf}", rows)

print("\nCorrelación diaria con la zona de ruido y cartera A + H (1 MNQ cada una):")
for nm, h in res.items():
    j = pd.concat([A, h], axis=1).fillna(0); j.columns = ["A", "H"]
    cmb = j.A + j.H; eq = cmb.cumsum()
    sh = lambda x: x.mean() / x.std() * np.sqrt(252)
    print(f"  {nm:46s} corr {j.corr().iloc[0,1]:+.2f} | A sola Sharpe {sh(j.A):.2f} DD {(j.A.cumsum()-j.A.cumsum().cummax()).min():.0f} | A+H Sharpe {sh(cmb):.2f} DD {(eq-eq.cummax()).min():.0f} total {cmb.sum():+.0f}")
