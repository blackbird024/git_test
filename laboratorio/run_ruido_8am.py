"""Zona de ruido anclada a las 8:00 NY (14:00 España/Italia), idea del usuario. Fijado antes de mirar:
- Día de 8:00 a 16:00 NY (96 velas de 5 min, datos Globex). "Apertura" = precio de las 8:00; cierre de ayer = 16:00.
- Ruido = media de |cierre_vela / apertura 8:00 − 1| de los 14 días completos anteriores, por vela.
- Decisiones al cierre de cada media hora desde 8:30 NY; mismas reglas (banda / media del día / stop 50 pts / 15:55).
Variantes: entradas 8:30-15:30 (día completo); 8:30-10:30 (hasta 16:30 España), salida normal o cierre forzado 11:30 NY.
1 MNQ, coste base. Regla: dev > 0 y val > 0."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
from backtests.intraday import Fill
from data.loaders import nq_1m, sessions
from execution_costs.costs import mnq
from run_ruido_stop import tabla, apex
from run_ruido_mejoras import medir, dd, racha

T0, N = 480, 480                      # 8:00 NY, 480 minutos
def dias():
    df = nq_1m(); fechas = {s.date.date() for s in sessions() if s.date.year >= 2018 and s.close_min == 390}
    t = df.index; mins = (t.hour * 60 + t.minute).to_numpy(); arr = df[["open", "high", "low", "close", "volume"]].to_numpy()
    sel = (mins >= T0) & (mins < T0 + N); out = []
    g = pd.Series(np.arange(len(df))[sel], index=t.date[sel])
    for d, idx in g.groupby(level=0):
        if d not in fechas: continue
        m = np.full((N, 5), np.nan); m[mins[idx.values] - T0] = arr[idx.values]; out.append((pd.Timestamp(d), m))
    return out

def b5(m):
    o = np.full((96, 4), np.nan)
    for k in range(96):
        x = m[5*k:5*k+5]; ok = ~np.isnan(x[:, 0])
        if ok.any(): y = x[ok]; o[k] = (y[0, 0], y[:, 1].max(), y[:, 2].min(), y[-1, 3])
    return o

def _day(date, m, b, sigma, pc, c, ini, ult, fin):
    o = b[0, 0]; ub, lb = max(o, pc) * (1 + sigma), min(o, pc) * (1 - sigma)
    tw = np.cumsum((b[:, 1] + b[:, 2] + b[:, 3]) / 3) / np.arange(1, 97); slip = c.slip
    st = dict(pos=0, e=0.0, ek=0, stop=np.nan, mae=0.0); out = []
    def cerrar(xk, xp, why):
        out.append((Fill(date, st["pos"], st["ek"], st["e"], st["stop"], np.nan, xk, xp, why, np.nan, st["pos"] * (xp - st["e"]), "8am"), st["mae"])); st["pos"] = 0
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
    for k in range(5, 95, 6):
        kk = 5 * (k + 1)
        if kk > fin: break
        if st["pos"] and prev is not None: vig(prev, kk)
        cl, px = b[k, 3], b[k + 1, 0]
        if st["pos"] == 1 and cl < max(ub[k], tw[k]): cerrar(kk, px - slip, "regla")
        elif st["pos"] == -1 and cl > min(lb[k], tw[k]): cerrar(kk, px + slip, "regla")
        if st["pos"] == 0 and ini <= kk <= ult and (cl > ub[k] or cl < lb[k]):
            p = 1 if cl > ub[k] else -1; e = px + p * slip; st.update(pos=p, e=e, ek=kk, mae=0.0, stop=e - p * 50)
        prev = kk
    if st["pos"]:
        fk = min(fin, 475); vig(prev, fk)
        if st["pos"]: cerrar(fk, b[fk // 5, 0] - st["pos"] * slip, "cierre")
    return out

def run(D, c, ini, ult, fin):
    out, hist, pc = [], [], None
    for date, m in D:
        b = b5(m); full = not np.isnan(b[:, 3]).any()
        if full and len(hist) >= 14 and pc is not None:
            out += _day(date, m, b, np.mean(hist[-14:], axis=0), pc, c, ini, ult, fin)
        if full: hist.append(np.abs(b[:, 3] / b[0, 0] - 1))
        pc = m[479, 3] if not np.isnan(m[479, 3]) else pc       # cierre de las 15:59
    return out

c = mnq("base"); D = dias(); cal = [d for d, _ in D]; print("días", len(D), cal[0].date(), cal[-1].date())
h = lambda k: f"{(T0+k)//60}:{(T0+k)%60:02d}"
for ini, ult, fin in [(30, 450, 475), (30, 150, 475), (30, 150, 210)]:
    d = tabla(run(D, c, ini, ult, fin), c); r = medir(d); x = d.net.to_numpy()
    by = {q: [] for q in cal}
    for t in d.itertuples(): by[t.date].append((t.net, t.mae - 1.5))
    days = [by[q] for q in cal]; idx = list(range(len(cal)))[:-60]
    ap = pd.DataFrame([apex(days[i:]) for i in idx], columns=["r", "d"])
    print(f"entradas {h(ini)}-{h(ult)} NY · salida {h(fin)} | " + " ".join(f"{p} {r[p]['media']:+.2f} ({r[p]['n']})" for p in ("dev","val","test","fwd")),
          f"| total {x.sum():.0f} DD {dd(x):.0f} racha {racha(x)} | años+ {(d.groupby(d.date.dt.year).net.sum()>0).sum()}/9 | APEX aprueba {100*(ap.r=='aprobado').mean():.0f}% pierde {100*(ap.r=='suspendido').mean():.0f}%", flush=True)
