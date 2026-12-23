"""Zona de ruido stop 50 con OBJETIVO FIJO (petición del usuario: buscar 1:2). Principal: objetivo 100 pts (2R).
Vecinos informativos: 75 (1,5R) y 150 (3R). Base: sin objetivo. El objetivo es una orden límite comprobada minuto a
minuto (se llena si el precio lo cruza 1 tick; sin deslizamiento); si en el mismo minuto tocan stop y objetivo, cuenta
el stop. Tras el objetivo se puede volver a entrar en la siguiente decisión (igual que tras un stop). 1 MNQ, coste base."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
from backtests.intraday import Fill
from data.loaders import sessions, bars5
from execution_costs.costs import mnq
from run_ruido_stop import tabla, apex
from run_ruido_mejoras import medir, dd, racha
from risk.topstep import Rules, attempt

def _day(s, b, sigma, pc, c, tgt):
    o = b[0, 0]; ub, lb = max(o, pc) * (1 + sigma), min(o, pc) * (1 - sigma)
    tw = np.cumsum((b[:, 1] + b[:, 2] + b[:, 3]) / 3) / np.arange(1, 79); slip, m = c.slip, s.m
    st = dict(pos=0, e=0.0, ek=0, mae=0.0); out = []
    def cerrar(xk, xp, why):
        out.append((Fill(s.date, st["pos"], st["ek"], st["e"], np.nan, np.nan, xk, xp, why, np.nan, st["pos"] * (xp - st["e"]), "obj"), st["mae"])); st["pos"] = 0
    def vig(k0, k1):
        for j in range(k0, k1):
            p = st["pos"]
            if p == 0 or np.isnan(m[j, 0]): continue
            stop = st["e"] - p * 50; obj = st["e"] + p * tgt if tgt else None
            adv = m[j, 2] if p == 1 else m[j, 1]; fav = m[j, 1] if p == 1 else m[j, 2]
            if p * (adv - stop) <= 0:
                px = (min(stop, m[j, 0]) if p == 1 else max(stop, m[j, 0])) - p * slip
                st["mae"] = min(st["mae"], p * (px - st["e"])); cerrar(j, px, "stop"); return
            st["mae"] = min(st["mae"], p * (adv - st["e"]))
            if obj is not None and p * (fav - obj) >= c.tick:
                cerrar(j, max(obj, m[j, 0]) if p == 1 else min(obj, m[j, 0]), "objetivo"); return
    prev = None
    for k in range(5, 77, 6):
        kk = 5 * (k + 1)
        if st["pos"] and prev is not None: vig(prev, kk)
        cl, px = b[k, 3], b[k + 1, 0]
        if st["pos"] == 1 and cl < max(ub[k], tw[k]): cerrar(kk, px - slip, "regla")
        elif st["pos"] == -1 and cl > min(lb[k], tw[k]): cerrar(kk, px + slip, "regla")
        if st["pos"] == 0 and (cl > ub[k] or cl < lb[k]):
            p = 1 if cl > ub[k] else -1; st.update(pos=p, e=px + p * slip, ek=kk, mae=0.0)
        prev = kk
    if st["pos"]:
        vig(prev, 385)
        if st["pos"]: cerrar(385, b[77, 0] - st["pos"] * slip, "cierre")
    return out

def run(S, c, tgt):
    out, hist, pc = [], [], None
    for s in S:
        b = bars5(s); full = len(b) == 78 and not np.isnan(b[:, 3]).any()
        if full and len(hist) >= 14 and pc is not None:
            out += _day(s, b, np.mean(hist[-14:], axis=0), pc, c, tgt)
        if full: hist.append(np.abs(b[:, 3] / b[0, 0] - 1))
        last = b[~np.isnan(b[:, 3])]; pc = last[-1, 3] if len(last) else pc
    return out

c = mnq("base"); S = [s for s in sessions() if s.date.year >= 2018]; cal = [pd.Timestamp(s.date) for s in S]; R = Rules.load()
for tgt in (None, 100, 75, 150):
    d = tabla(run(S, c, tgt), c); r = medir(d); x = d.net.to_numpy()
    by = {q: [] for q in cal}
    for t in d.itertuples(): by[t.date].append((t.net, t.mae - 1.5))
    days = [by[q] for q in cal]; idx = list(range(len(cal)))[:-60]
    ap = pd.DataFrame([apex(days[i:]) for i in idx], columns=["r", "d"])
    print(f"objetivo {tgt or 'ninguno'} | " + " ".join(f"{p} {r[p]['media']:+.2f}" for p in ("dev","val","test","fwd")),
          f"| acierto {100*(x>0).mean():.0f}% | total {x.sum():.0f} DD {dd(x):.0f} racha {racha(x)} | años+ {(d.groupby(d.date.dt.year).net.sum()>0).sum()}/9 | APEX aprueba {100*(ap.r=='aprobado').mean():.0f}% pierde {100*(ap.r=='suspendido').mean():.0f}% días {ap[ap.r=='aprobado'].d.median()}", flush=True)
