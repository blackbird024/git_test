"""Zona de ruido con otra frecuencia de revisión (petición del usuario: «¿en otra temporalidad?»). Mismas reglas
(banda de 14 días por vela de 5 min, salida por banda/media, cierre 15:55); solo cambia cada cuánto se decide:
cada 15 min (10:00, 10:15 … 15:30), 30 min (base) o 60 min (10:30 … 15:30). NQ: 1 MNQ, stop 50 / objetivo 100,
coste 1,75 pts. ORO (GC.v.0, sesión 9:30-16:00 NY): 1 MGC, stop 10 / objetivo 20 (100/200 $), coste 0,55 pts."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
from data.loaders import sessions, bars5
from run_ruido_mejoras import dd, racha
PARTS = [("dev", "2018-01-01", "2021-12-31"), ("val", "2022-01-01", "2024-12-31"), ("test", "2025-01-01", "2026-10-02"), ("fwd", "2026-10-03", "2026-12-31")]

def dia(b, sigma, pc, paso, fase, SL, TP, coste):
    o = b[0, 0]; ub, lb = max(o, pc) * (1 + sigma), min(o, pc) * (1 - sigma)
    tw = np.cumsum((b[:, 1] + b[:, 2] + b[:, 3]) / 3) / np.arange(1, 79); pos, ent, res = 0, 0.0, []
    for k in range(78):
        if pos:
            if (b[k, 2] <= ent - SL) if pos == 1 else (b[k, 1] >= ent + SL): res.append(-SL - coste); pos = 0
            elif (b[k, 1] >= ent + TP) if pos == 1 else (b[k, 2] <= ent - TP): res.append(TP - coste); pos = 0
        end = 570 + 5 * (k + 1)
        if 600 <= end <= 930 and (end - fase) % paso == 0:
            cl = b[k, 3]
            if (pos == 1 and cl < max(ub[k], tw[k])) or (pos == -1 and cl > min(lb[k], tw[k])): res.append(pos * (cl - ent) - coste); pos = 0
            if pos == 0 and (cl > ub[k] or cl < lb[k]): pos = 1 if cl > ub[k] else -1; ent = cl
        if end == 955 and pos: res.append(pos * (b[k, 3] - ent) - coste); pos = 0
    return res

def correr(B, pv, SL, TP, coste, paso, fase):
    rows, hist, pc = [], [], None
    for d, b in B:
        full = b is not None and len(b) == 78 and not np.isnan(b[:, 3]).any()
        if full and len(hist) >= 14 and pc is not None:
            rows += [(d, r * pv) for r in dia(b, np.mean(hist[-14:], axis=0), pc, paso, fase, SL, TP, coste)]
        if full: hist.append(np.abs(b[:, 3] / b[0, 0] - 1))
        if b is not None:
            last = b[~np.isnan(b[:, 3])]
            if len(last): pc = last[-1, 3]
    d = pd.DataFrame(rows, columns=["date", "usd"]); x = d.usd.to_numpy()
    return d, x

NQ = [(pd.Timestamp(s.date), bars5(s)) for s in sessions() if s.date.year >= 2018]
g = pd.read_pickle(Path(__file__).resolve().parents[1] / "alpaca/.lab_cache/databento_gc_1m_2018_2026.pkl")
g.index = g.index.tz_convert("America/New_York"); hm = g.index.hour * 60 + g.index.minute
g = g[(hm >= 570) & (hm < 960)].copy(); g["k"] = ((g.index.hour * 60 + g.index.minute) - 570) // 5
GC = []
for d, x in g.groupby(g.index.tz_localize(None).normalize()):
    if d.year < 2018 or x.instrument_id.nunique() > 1: GC.append((d, None)); continue
    a = x.groupby("k").agg(o=("open", "first"), h=("high", "max"), l=("low", "min"), c=("close", "last")).reindex(range(78))
    GC.append((d, a.to_numpy()))
for nom, B, pv, SL, TP, coste in (("NQ", NQ, 2.0, 50, 100, 1.75), ("ORO", GC, 10.0, 10, 20, 0.55)):
    for lab, paso, fase in (("cada 15 min", 15, 570), ("cada 30 min (base)", 30, 570), ("cada 60 min (y media)", 60, 630)):
        d, x = correr(B, pv, SL, TP, coste, paso, fase)
        per = {p: d[(d.date >= a) & (d.date <= b)].usd for p, a, b in PARTS}
        pasa = per["dev"].mean() > 0 and per["val"].mean() > 0
        print(f"{'✅' if pasa else '❌'} {nom:3s} {lab:22s} | " + " · ".join(f"{p} {v.mean():+6.2f}$ ({len(v)})" for p, v in per.items()) +
              f" | total {x.sum():+.0f}$ DD {dd(x):.0f} racha {racha(x)} acierto {100*(x>0).mean():.0f}% años+ {(d.groupby(d.date.dt.year).usd.sum()>0).sum()}/9", flush=True)
