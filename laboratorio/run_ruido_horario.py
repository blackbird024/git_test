"""Zona de ruido stop 50 con horario de entrada reducido (petición del usuario: entradas solo hasta las 16:30 España =
10:30 NY). Variantes fijadas antes de mirar: última entrada 10:30 / 11:00 / 12:00 NY (base = 15:30);
salida normal (reglas hasta 15:55) o cierre forzado a las 11:30 NY (17:30 Italia/España, fin del horario del bloqueador).
Tras la última hora de entrada solo se gestionan las salidas. 1 MNQ, coste base. Regla: dev > 0 y val > 0."""
import sys
from datetime import datetime
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_ruido_stop as RS
from run_ruido_stop import tabla, apex
from run_ruido_mejoras import medir, dd, racha
from data.loaders import sessions, bars5
from execution_costs.costs import mnq
from risk.topstep import Rules, attempt


# Implementación directa (copia de run_ruido_stop._day con dos parámetros más)
def _day(s, b, sigma, pc, c, step, stop_pts, ult_k, fin_k, ini_k=0):
    from backtests.intraday import Fill
    o = b[0, 0]; ub, lb = max(o, pc) * (1 + sigma), min(o, pc) * (1 - sigma)
    tw = np.cumsum((b[:, 1] + b[:, 2] + b[:, 3]) / 3) / np.arange(1, 79)
    slip, m = c.slip, s.m
    st = dict(pos=0, e=0.0, ek=0, stop=np.nan, mae=0.0); out = []
    def cerrar(xk, xp, why):
        out.append((Fill(s.date, st["pos"], st["ek"], st["e"], st["stop"], np.nan, xk, xp, why, np.nan, st["pos"] * (xp - st["e"]), "h"), st["mae"])); st["pos"] = 0
    def vig(k0, k1):
        for j in range(k0, k1):
            p = st["pos"]
            if p == 0 or np.isnan(m[j, 0]): continue
            adv = m[j, 2] if p == 1 else m[j, 1]
            if p * (adv - st["stop"]) <= 0:
                px = (min(st["stop"], m[j, 0]) if p == 1 else max(st["stop"], m[j, 0])) - p * slip
                st["mae"] = min(st["mae"], p * (px - st["e"])); cerrar(j, px, "stop"); return
            st["mae"] = min(st["mae"], p * (adv - st["e"]))
    prev = None
    for k in range(step - 1, 77, step):
        kk = 5 * (k + 1)
        if kk > fin_k: break
        if st["pos"] and prev is not None: vig(prev, kk)
        cl, px = b[k, 3], b[k + 1, 0]
        if st["pos"] == 1 and cl < max(ub[k], tw[k]): cerrar(kk, px - slip, "regla")
        elif st["pos"] == -1 and cl > min(lb[k], tw[k]): cerrar(kk, px + slip, "regla")
        if st["pos"] == 0 and ini_k <= kk <= ult_k and (cl > ub[k] or cl < lb[k]):
            p = 1 if cl > ub[k] else -1; e = px + p * slip
            st.update(pos=p, e=e, ek=kk, mae=0.0, stop=e - p * stop_pts)
        prev = kk
    if st["pos"]:
        fk = min(fin_k, 385); vig(prev, fk)
        if st["pos"]: cerrar(fk, b[fk // 5, 0] - st["pos"] * slip, "cierre")
    return out

def run(S, c, ult_k, fin_k, lookback=14, ini_k=0):
    out, hist, pc = [], [], None
    for s in S:
        b = bars5(s); full = len(b) == 78 and not np.isnan(b[:, 3]).any()
        if full and len(hist) >= lookback and pc is not None:
            out += _day(s, b, np.mean(hist[-lookback:], axis=0), pc, c, 6, 50, ult_k, fin_k, ini_k)
        if full: hist.append(np.abs(b[:, 3] / b[0, 0] - 1))
        last = b[~np.isnan(b[:, 3])]; pc = last[-1, 3] if len(last) else pc
    return out

c = mnq("base"); S = [s for s in sessions() if s.date.year >= 2018]; cal = [pd.Timestamp(s.date) for s in S]; R = Rules.load()
VARS = [(0, 360, 385), (0, 30, 385), (0, 60, 385), (0, 150, 385), (0, 30, 120), (0, 60, 120),
        (150, 360, 385), (210, 360, 385), (270, 360, 385)]   # desde 12:00 / 13:00 / 14:00 NY (2.ª ronda, idea del usuario)
for ini, ult, fin in VARS:
    d = tabla(run(S, c, ult, fin, ini_k=ini), c); r = medir(d); x = d.net.to_numpy()
    by = {q: [] for q in cal}
    for t in d.itertuples(): by[t.date].append((t.net, t.mae - 1.5))
    days = [by[q] for q in cal]; idx = [i for i, q in enumerate(cal) if q >= pd.Timestamp("2018-01-01")][:-60]
    ap = pd.DataFrame([apex(days[i:]) for i in idx], columns=["r", "d"])
    h = lambda k: f"{(570+k)//60}:{(570+k)%60:02d}"
    print(f"entradas {h(ini) if ini else h(30)}-{h(ult)} NY · salida {h(fin)} | " + " ".join(f"{p} {r[p]['media']:+.2f} ({r[p]['n']})" for p in ("dev","val","test","fwd")),
          f"| total {x.sum():.0f} DD {dd(x):.0f} racha {racha(x)} | años+ {(d.groupby(d.date.dt.year).net.sum()>0).sum()}/9 | APEX aprueba {100*(ap.r=='aprobado').mean():.0f}% pierde {100*(ap.r=='suspendido').mean():.0f}% días {ap[ap.r=='aprobado'].d.median()}", flush=True)
