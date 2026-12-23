"""Zona de ruido en NQ anclada a las 10:00 de España (04:00 NY, sesión de Londres), petición del usuario. Fijado antes:
ventana 04:00-09:25 NY (65 velas de 5 min), banda de 14 días por vela, ref = máx/mín(apertura 04:00, cierre de NY de
ayer 16:00); revisiones cada 30 min de 04:30 a 09:00 NY (10:30-15:00 España); salida por banda/media de la ventana;
cierre 09:25 NY (15:25 España). 1 MNQ, coste 1,75 pts; stop/objetivo 50/100 y 25/50 (menos volatilidad que en NY)."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
from data.loaders import nq_1m, sessions
from run_ruido_mejoras import dd, racha
COSTE = 1.75; A0 = 240; NB = 65
PARTS = [("dev", "2018-01-01", "2021-12-31"), ("val", "2022-01-01", "2024-12-31"), ("test", "2025-01-01", "2026-10-02"), ("fwd", "2026-10-03", "2026-12-31")]
df = nq_1m(); t = df.index; hm = t.hour * 60 + t.minute
w = df[(hm >= A0) & (hm < A0 + 5 * NB)].copy()
w["k"] = ((w.index.hour * 60 + w.index.minute) - A0) // 5; w["d"] = w.index.tz_localize(None).normalize()
cierreNY = {pd.Timestamp(s.date): s.m[:s.close_min][~np.isnan(s.m[:s.close_min, 3])][-1, 3] for s in sessions()}
fechasNY = sorted(cierreNY)
B = {}
for d, x in w.groupby("d"):
    if x.instrument_id.nunique() > 1: continue
    a = x.groupby("k").agg(o=("open", "first"), h=("high", "max"), l=("low", "min"), c=("close", "last")).reindex(range(NB)).to_numpy()
    B[d] = a

def dia(b, sigma, pc, SL, TP):
    o = b[0, 0]; ub, lb = max(o, pc) * (1 + sigma), min(o, pc) * (1 - sigma)
    tw = np.cumsum((b[:, 1] + b[:, 2] + b[:, 3]) / 3) / np.arange(1, NB + 1); pos, ent, res = 0, 0.0, []
    for k in range(NB):
        if pos:
            if (b[k, 2] <= ent - SL) if pos == 1 else (b[k, 1] >= ent + SL): res.append(-SL - COSTE); pos = 0
            elif (b[k, 1] >= ent + TP) if pos == 1 else (b[k, 2] <= ent - TP): res.append(TP - COSTE); pos = 0
        end = A0 + 5 * (k + 1)
        if A0 + 30 <= end <= 540 and (end - A0) % 30 == 0:
            cl = b[k, 3]
            if (pos == 1 and cl < max(ub[k], tw[k])) or (pos == -1 and cl > min(lb[k], tw[k])): res.append(pos * (cl - ent) - COSTE); pos = 0
            if pos == 0 and (cl > ub[k] or cl < lb[k]): pos = 1 if cl > ub[k] else -1; ent = cl
        if k == NB - 1 and pos: res.append(pos * (b[k, 3] - ent) - COSTE); pos = 0
    return res

for SL, TP in ((50, 100), (25, 50)):
    rows, hist = [], []
    for d in sorted(B):
        b = B[d]; full = not np.isnan(b[:, 3]).any()
        i = np.searchsorted(fechasNY, d) - 1
        pc = cierreNY[fechasNY[i]] if i >= 0 else None
        if full and len(hist) >= 14 and pc is not None and d.year >= 2018:
            rows += [(d, r * 2) for r in dia(b, np.mean(hist[-14:], axis=0), pc, SL, TP)]
        if full: hist.append(np.abs(b[:, 3] / b[0, 0] - 1))
    dd_ = pd.DataFrame(rows, columns=["date", "usd"]); x = dd_.usd.to_numpy()
    per = {p: dd_[(dd_.date >= a) & (dd_.date <= b_)].usd for p, a, b_ in PARTS}
    pasa = per["dev"].mean() > 0 and per["val"].mean() > 0
    print(f"{'✅' if pasa else '❌'} NQ Londres 10:00 España {SL}/{TP} | " + " · ".join(f"{p} {v.mean():+.2f}$ ({len(v)})" for p, v in per.items()) +
          f" | total {x.sum():+.0f}$ DD {dd(x):.0f} racha {racha(x)} acierto {100*(x>0).mean():.0f}% años+ {(dd_.groupby(dd_.date.dt.year).usd.sum()>0).sum()}/9", flush=True)
