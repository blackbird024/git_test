"""Zona de ruido stop 50 / obj 100 con ENTRADA EN REVERSA al tocar el stop (idea del usuario). Fijado antes de mirar:
- Solo se gira una entrada original de la banda (no se gira una reversa). Entrada de la reversa al precio de salida del stop
  (con el deslizamiento base) y con su propio stop 50 / objetivo 100.
- A: la reversa se gestiona igual que cualquier posición (salida por banda/media en las decisiones de media hora).
- B: la reversa solo sale por stop, objetivo o a las 15:55.
1 MNQ, coste base. Base para comparar: sin reversa."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
from backtests.intraday import Fill
from data.loaders import sessions, bars5
from execution_costs.costs import mnq
from run_ruido_stop import tabla, apex
from run_ruido_mejoras import medir, dd, racha

def _day(s, b, sigma, pc, c, modo):
    o = b[0, 0]; ub, lb = max(o, pc) * (1 + sigma), min(o, pc) * (1 - sigma)
    tw = np.cumsum((b[:, 1] + b[:, 2] + b[:, 3]) / 3) / np.arange(1, 79); slip, m = c.slip, s.m
    st = dict(pos=0, e=0.0, ek=0, mae=0.0, rev=False); out = []
    def cerrar(xk, xp, why):
        out.append((Fill(s.date, st["pos"], st["ek"], st["e"], np.nan, np.nan, xk, xp, why, np.nan, st["pos"] * (xp - st["e"]), "rev"), st["mae"])); st["pos"] = 0
    def vig(k0, k1):
        j = k0
        while j < k1:
            p = st["pos"]
            if p == 0 or np.isnan(m[j, 0]): j += 1; continue
            stop = st["e"] - p * 50; obj = st["e"] + p * 100
            adv = m[j, 2] if p == 1 else m[j, 1]; fav = m[j, 1] if p == 1 else m[j, 2]
            if p * (adv - stop) <= 0:
                px = (min(stop, m[j, 0]) if p == 1 else max(stop, m[j, 0])) - p * slip
                st["mae"] = min(st["mae"], p * (px - st["e"])); era_rev = st["rev"]; cerrar(j, px, "stop")
                if modo and not era_rev:
                    q = -p; st.update(pos=q, e=px + q * slip, ek=j, mae=0.0, rev=True)
                    j += 1; continue           # la reversa empieza a vigilarse en el minuto siguiente
                return
            st["mae"] = min(st["mae"], p * (adv - st["e"]))
            if p * (fav - obj) >= c.tick:
                cerrar(j, max(obj, m[j, 0]) if p == 1 else min(obj, m[j, 0]), "objetivo"); return
            j += 1
    prev = None
    for k in range(5, 77, 6):
        kk = 5 * (k + 1)
        if st["pos"] and prev is not None: vig(prev, kk)
        cl, px = b[k, 3], b[k + 1, 0]
        gestiona = not (st["rev"] and modo == "B")
        if gestiona and st["pos"] == 1 and cl < max(ub[k], tw[k]): cerrar(kk, px - slip, "regla")
        elif gestiona and st["pos"] == -1 and cl > min(lb[k], tw[k]): cerrar(kk, px + slip, "regla")
        if st["pos"] == 0 and (cl > ub[k] or cl < lb[k]):
            p = 1 if cl > ub[k] else -1; st.update(pos=p, e=px + p * slip, ek=kk, mae=0.0, rev=False)
        prev = kk
    if st["pos"]:
        vig(prev, 385)
        if st["pos"]: cerrar(385, b[77, 0] - st["pos"] * slip, "cierre")
    return out

def run(S, c, modo):
    out, hist, pc = [], [], None
    for s in S:
        b = bars5(s); full = len(b) == 78 and not np.isnan(b[:, 3]).any()
        if full and len(hist) >= 14 and pc is not None:
            out += _day(s, b, np.mean(hist[-14:], axis=0), pc, c, modo)
        if full: hist.append(np.abs(b[:, 3] / b[0, 0] - 1))
        last = b[~np.isnan(b[:, 3])]; pc = last[-1, 3] if len(last) else pc
    return out

c = mnq("base"); S = [s for s in sessions() if s.date.year >= 2018]; cal = [pd.Timestamp(s.date) for s in S]
for modo in (None, "A", "B"):
    d = tabla(run(S, c, modo), c); r = medir(d); x = d.net.to_numpy()
    by = {q: [] for q in cal}
    for t in d.itertuples(): by[t.date].append((2 * t.net, 2 * (t.mae - 1.5)))
    days = [by[q] for q in cal]; idx = list(range(len(cal)))[:-60]
    ap = pd.DataFrame([apex(days[i:]) for i in idx], columns=["r", "d"])
    print(f"reversa {modo or 'no'} | " + " ".join(f"{p} {r[p]['media']:+.2f} ({r[p]['n']})" for p in ("dev","val","test","fwd")),
          f"| acierto {100*(x>0).mean():.0f}% | total {x.sum():.0f} DD {dd(x):.0f} racha {racha(x)} | años+ {(d.groupby(d.date.dt.year).net.sum()>0).sum()}/9 | APEX 2 MNQ fijos aprueba {100*(ap.r=='aprobado').mean():.0f}% pierde {100*(ap.r=='suspendido').mean():.0f}%", flush=True)
