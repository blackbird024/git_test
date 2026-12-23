"""Zona de ruido stop 50 / obj 100 limitando operaciones (o STOPS, modo="stops") por día (idea del usuario: 1 por día; vecinos 2 y 3).
Tras alcanzar el máximo de ENTRADAS del día no se abre ninguna más; la posición abierta se gestiona igual. 1 MNQ."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
from backtests.intraday import Fill
from data.loaders import sessions, bars5
from execution_costs.costs import mnq
from run_ruido_stop import tabla
from run_ruido_mejoras import medir, dd, racha

def _day(s, b, sigma, pc, c, maxe, modo="entradas"):
    o = b[0, 0]; ub, lb = max(o, pc) * (1 + sigma), min(o, pc) * (1 - sigma)
    tw = np.cumsum((b[:, 1] + b[:, 2] + b[:, 3]) / 3) / np.arange(1, 79); slip, m = c.slip, s.m
    st = dict(pos=0, e=0.0, ek=0, mae=0.0, n=0, stops=0); out = []
    def cerrar(xk, xp, why):
        out.append((Fill(s.date, st["pos"], st["ek"], st["e"], np.nan, np.nan, xk, xp, why, np.nan, st["pos"] * (xp - st["e"]), "max"), st["mae"])); st["pos"] = 0
        if why == "stop": st["stops"] += 1
    def vig(k0, k1):
        for j in range(k0, k1):
            p = st["pos"]
            if p == 0 or np.isnan(m[j, 0]): continue
            stop = st["e"] - p * 50; obj = st["e"] + p * 100
            adv = m[j, 2] if p == 1 else m[j, 1]; fav = m[j, 1] if p == 1 else m[j, 2]
            if p * (adv - stop) <= 0:
                px = (min(stop, m[j, 0]) if p == 1 else max(stop, m[j, 0])) - p * slip
                st["mae"] = min(st["mae"], p * (px - st["e"])); cerrar(j, px, "stop"); return
            st["mae"] = min(st["mae"], p * (adv - st["e"]))
            if p * (fav - obj) >= c.tick:
                cerrar(j, max(obj, m[j, 0]) if p == 1 else min(obj, m[j, 0]), "objetivo"); return
    prev = None
    for k in range(5, 77, 6):
        kk = 5 * (k + 1)
        if st["pos"] and prev is not None: vig(prev, kk)
        cl, px = b[k, 3], b[k + 1, 0]
        if st["pos"] == 1 and cl < max(ub[k], tw[k]): cerrar(kk, px - slip, "regla")
        elif st["pos"] == -1 and cl > min(lb[k], tw[k]): cerrar(kk, px + slip, "regla")
        if st["pos"] == 0 and (st["n"] if modo == "entradas" else st["stops"]) < maxe and (cl > ub[k] or cl < lb[k]):
            p = 1 if cl > ub[k] else -1; st.update(pos=p, e=px + p * slip, ek=kk, mae=0.0, n=st["n"] + 1)
        prev = kk
    if st["pos"]:
        vig(prev, 385)
        if st["pos"]: cerrar(385, b[77, 0] - st["pos"] * slip, "cierre")
    return out

def run(S, c, maxe, modo="entradas"):
    out, hist, pc = [], [], None
    for s in S:
        b = bars5(s); full = len(b) == 78 and not np.isnan(b[:, 3]).any()
        if full and len(hist) >= 14 and pc is not None:
            out += _day(s, b, np.mean(hist[-14:], axis=0), pc, c, maxe, modo)
        if full: hist.append(np.abs(b[:, 3] / b[0, 0] - 1))
        last = b[~np.isnan(b[:, 3])]; pc = last[-1, 3] if len(last) else pc
    return out

def apex_dyn(days, baja=1000, target=3000, ddl=2500, lock=50100, start=50000, max_days=250):
    bal = peak = start
    for n, tr in enumerate(days[:max_days], 1):
        for pnl, mae in tr:
            q = 1 if (baja and peak - bal >= baja) else 2
            if bal + q * mae <= min(peak - ddl, lock): return "suspendido", n
            bal += q * pnl; peak = max(peak, bal)
            if bal <= min(peak - ddl, lock): return "suspendido", n
        if bal - start >= target: return "aprobado", n
    return "sin_resolver", max_days

c = mnq("base"); S = [s for s in sessions() if s.date.year >= 2018]; cal = [pd.Timestamp(s.date) for s in S]
import sys as _s
MODO = _s.argv[1] if len(_s.argv) > 1 else "entradas"
for maxe in ((1, 2, 3, 99) if MODO == "entradas" else (1, 2)):
    d = tabla(run(S, c, maxe, MODO), c); r = medir(d); x = d.net.to_numpy()
    by = {q: [] for q in cal}
    for t in d.itertuples(): by[t.date].append((t.net, t.mae - 1.5))
    days = [by[q] for q in cal]; res = []
    for lab, a in (("2022-26", "2022-01-01"), ("2018-26", "2018-01-01")):
        idx = [i for i, q in enumerate(cal) if q >= pd.Timestamp(a)][:-60]
        rr = pd.DataFrame([apex_dyn(days[i:]) for i in idx], columns=["r", "d"])
        res.append(f"{lab} {100*(rr.r=='aprobado').mean():.0f}%/{100*(rr.r=='suspendido').mean():.0f}% d{rr[rr.r=='aprobado'].d.median()}")
    print(f"{MODO} max {maxe} | " + " ".join(f"{p} {r[p]['media']:+.2f} ({r[p]['n']})" for p in ("dev","val","test","fwd")),
          f"| acierto {100*(x>0).mean():.0f}% | total {x.sum():.0f} DD {dd(x):.0f} racha {racha(x)} | años+ {(d.groupby(d.date.dt.year).net.sum()>0).sum()}/9 | APEX aprueba/pierde " + " · ".join(res), flush=True)
