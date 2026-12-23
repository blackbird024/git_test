"""Estrategias para ORO (petición del usuario). GC.v.0 1 min 2018→2026-12-22, operado como 1 MGC (10 $/pt, tick 0,1),
coste 2 ticks/lado + 0,75 $/lado ≈ 5,5 $ por operación. Ya descartado antes en oro: zona de ruido NY/Asia/Londres,
40 variantes de Londres, reversión del ORB, setup de Hinojosa (+LuxAlgo). Hipótesis NUEVAS fijadas antes de mirar:
G1 Estacionalidad horaria (literatura: el oro sube fuera del horario de EE. UU. y cae durante él):
   a) largo 18:00 ET (día anterior) → 8:20 ET; b) corto 8:20 → 13:30 ET (sesión COMEX).
G2 Fijación de Londres PM (15:00 Londres ≈ 10:00 ET): el movimiento 9:00→10:00 ET se revierte → en contra 10:00 → 12:00.
G3 Datos de EE. UU. (8:30 ET): a favor del movimiento 8:30 → 8:45; se mantiene hasta 11:00; stop 10 $ (100 $/MGC).
G4 Tendencia diaria (capital propio): Donchian 20/10 con cierres de las 17:00 ET, largo y corto.
Días con cambio de contrato dentro de la ventana: fuera. Regla: dev (2018-21) > 0 y val (2022-24) > 0, n_val >= 30."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_ruido_mejoras import dd, racha
PV, COSTE_USD = 10.0, 5.5
PARTS = [("dev", "2018-01-01", "2021-12-31"), ("val", "2022-01-01", "2024-12-31"), ("test", "2025-01-01", "2026-10-02"), ("fwd", "2026-10-03", "2026-12-31")]
g = pd.read_pickle(Path(__file__).resolve().parents[1] / "alpaca/.lab_cache/databento_gc_1m_2018_2026.pkl")
g.index = g.index.tz_convert("America/New_York")
g = g[["open", "high", "low", "close", "instrument_id"]]
# día de negociación: empieza a las 18:00 ET
td = (g.index + pd.Timedelta(hours=6)).normalize().tz_localize(None)
g["td"] = td; g["hm"] = g.index.hour * 60 + g.index.minute
G = dict(tuple(g.groupby("td")))

def precio(x, hm):
    """último cierre a la hora hm (minutos desde 0:00 ET) o antes, dentro del día de negociación"""
    y = x[x.hm <= hm] if hm >= 18 * 60 or True else x
    return y

def ventana(x, h0, h1):
    """filas entre h0 y h1 (minutos ET, h0 puede ser de la tarde anterior si >= 1080)"""
    hm = x.hm.to_numpy(); ord_ = np.where(hm >= 1080, hm - 1440, hm)
    a0 = h0 - 1440 if h0 >= 1080 else h0; a1 = h1 - 1440 if h1 >= 1080 else h1
    return x[(ord_ >= a0) & (ord_ < a1)]

def informe(nom, rows):
    d = pd.DataFrame(rows, columns=["date", "usd"]); x = d.usd.to_numpy()
    per = {p: d[(d.date >= a) & (d.date <= b)].usd for p, a, b in PARTS}
    pasa = per["dev"].mean() > 0 and per["val"].mean() > 0 and len(per["val"]) >= 30
    pf = x[x > 0].sum() / max(-x[x <= 0].sum(), 1e-9)
    print(f"{'✅' if pasa else '❌'} {nom:58s} | " + " · ".join(f"{p} {v.mean():+6.1f}$ ({len(v)})" for p, v in per.items()) +
          f" | PF {pf:.2f} total {x.sum():+.0f}$ DD {dd(x):.0f} racha {racha(x)} acierto {100*(x>0).mean():.0f}% años+ {(d.groupby(d.date.dt.year).usd.sum()>0).sum()}/9", flush=True)

R = {k: [] for k in ("G1a", "G1b", "G2", "G3")}
for d, x in G.items():
    if d.year < 2018 or d.dayofweek >= 5: continue
    def seg(h0, h1):
        w = ventana(x, h0, h1)
        if len(w) < 5 or w.instrument_id.nunique() > 1: return None
        return w
    w = seg(1080, 500)
    if w is not None: R["G1a"].append((d, (w.close.iloc[-1] - w.open.iloc[0]) * PV - COSTE_USD))
    w = seg(500, 810)
    if w is not None: R["G1b"].append((d, -(w.close.iloc[-1] - w.open.iloc[0]) * PV - COSTE_USD))
    w1 = seg(540, 600); w2 = seg(600, 720)
    if w1 is not None and w2 is not None:
        lado = -np.sign(w1.close.iloc[-1] - w1.open.iloc[0])
        if lado: R["G2"].append((d, lado * (w2.close.iloc[-1] - w2.open.iloc[0]) * PV - COSTE_USD))
    w1 = seg(510, 525); w2 = seg(525, 660)
    if w1 is not None and w2 is not None:
        lado = np.sign(w1.close.iloc[-1] - w1.open.iloc[0]); e = w2.open.iloc[0]
        if lado:
            hit = (w2.low <= e - 10).to_numpy() if lado == 1 else (w2.high >= e + 10).to_numpy()
            pts = -10 if hit.any() else lado * (w2.close.iloc[-1] - e)
            R["G3"].append((d, pts * PV - COSTE_USD))
informe("G1a largo 18:00 → 8:20 ET (Asia + Londres)", R["G1a"])
informe("G1b corto 8:20 → 13:30 ET (COMEX)", R["G1b"])
informe("G2 en contra del 9:00→10:00 tras la fijación, hasta 12:00", R["G2"])
informe("G3 a favor del dato 8:30→8:45, hasta 11:00, stop 10 $", R["G3"])

# G4 Donchian diario
day = g[g.hm == 1019].copy(); day["td"] = day.index.tz_localize(None).normalize()
dc = g.groupby("td").agg(h=("high", "max"), l=("low", "min"), c=("close", "last"), ins=("instrument_id", "last"))
dc = dc[dc.index.dayofweek < 5]
c, h, l, ins = dc.c.to_numpy(), dc.h.to_numpy(), dc.l.to_numpy(), dc.ins.to_numpy()
hh20 = pd.Series(h).rolling(20).max().shift(1).to_numpy(); ll20 = pd.Series(l).rolling(20).min().shift(1).to_numpy()
hh10 = pd.Series(h).rolling(10).max().shift(1).to_numpy(); ll10 = pd.Series(l).rolling(10).min().shift(1).to_numpy()
rows = []; pos = 0; acc = 0.0
for i in range(21, len(c)):
    if pos:
        acc += pos * (c[i] - c[i - 1]) * PV if ins[i] == ins[i - 1] else 0.0
        if (pos == 1 and c[i] < ll10[i]) or (pos == -1 and c[i] > hh10[i]):
            rows.append((dc.index[i], acc - COSTE_USD)); pos = 0
    if pos == 0:
        if c[i] > hh20[i]: pos = 1; acc = 0.0
        elif c[i] < ll20[i]: pos = -1; acc = 0.0
informe("G4 Donchian 20/10 diario (capital propio)", [(pd.Timestamp(a), b) for a, b in rows if pd.Timestamp(a) >= pd.Timestamp("2018-01-01")])
