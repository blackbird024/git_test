"""Zona de ruido en NQ (MNQ) — adaptado de la versión de oro en las sesiones de ASIA y LONDRES (petición del usuario). Fijado antes de mirar:
- ASIA:    ancla 20:00 NY (2:00 Italia), sesión 20:00-02:00 NY (72 velas de 5 min), decisiones cada 30 min 20:30-01:30,
           cierre 01:55. Se ancla el domingo-jueves por la tarde (la sesión pertenece al día siguiente).
- LONDRES: ancla 03:00 NY (9:00 Italia), sesión 03:00-08:00 NY (60 velas), decisiones 03:30-07:30, cierre 07:55.
- "Apertura" = precio a la hora del ancla; "cierre de ayer" = cierre de la misma sesión del día anterior.
- Ruido = media de |cierre_vela / apertura − 1| de las 14 sesiones completas anteriores (todas las velas de 5 min).
- Mismas reglas que en NQ: banda / media del día / reentrada; stop 10 $ (= 100 $ por MGC, como 50 pts en MNQ) y objetivo
  20 $ (1:2), y como control sin stop ni objetivo. 1 MGC, coste base (2 ticks/lado, 0,75 $/lado).
Regla: dev (2018-21) > 0 y val (2022-24) > 0. Prueba 2025-26 y forward oct-dic 2026 aparte."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_ruido_mejoras import dd, racha

ROOT = Path(__file__).resolve().parent
PV, TICK, SLIP, FIJO = 2.0, 0.25, 0.5, 0.75
PARTS = [("dev", "2018-01-01", "2021-12-31"), ("val", "2022-01-01", "2024-12-31"),
         ("test", "2025-01-01", "2026-10-02"), ("fwd", "2026-10-03", "2026-12-31")]
SES = {"ASIA": dict(h=20, nb=72, dias=(6, 0, 1, 2, 3))}

def cargar():
    C = ROOT.parent / "alpaca" / ".lab_cache"
    df = pd.concat([pd.read_pickle(C / "databento_nq_1m_2018_2024.pkl"), pd.read_pickle(C / "databento_glbx_1m.pkl")])
    df = df[df["symbol"] == "NQ.c.0"].sort_index()
    df = df[~df.index.duplicated()]
    df.index = df.index.tz_convert("America/New_York")
    return df[["open", "high", "low", "close"]]

def sesiones(df, h, nb):
    N = nb * 5
    t = df.index; arr = df.to_numpy()
    base = t.normalize() + pd.Timedelta(hours=h)
    anchor = np.where(t >= base, base, base - pd.Timedelta(days=1))
    off = ((t - pd.DatetimeIndex(anchor)).total_seconds() // 60).astype(int)
    sel = off < N
    g = pd.Series(np.arange(len(df))[sel], index=pd.DatetimeIndex(anchor)[sel])
    out = []
    for a, idx in g.groupby(level=0):
        m = np.full((N, 4), np.nan); m[off[idx.values]] = arr[idx.values]; out.append((a, m))
    return out

def b5(m, nb):
    o = np.full((nb, 4), np.nan)
    for k in range(nb):
        x = m[5*k:5*k+5]; ok = ~np.isnan(x[:, 0])
        if ok.any(): y = x[ok]; o[k] = (y[0, 0], y[:, 1].max(), y[:, 2].min(), y[-1, 3])
    return o

def dia(m, b, sigma, pc, nb, stop, tgt):
    o = b[0, 0]; ub, lb = max(o, pc) * (1 + sigma), min(o, pc) * (1 - sigma)
    tw = np.cumsum((b[:, 1] + b[:, 2] + b[:, 3]) / 3) / np.arange(1, nb + 1)
    st = dict(pos=0, e=0.0); res = []
    def cerrar(xp): res.append(st["pos"] * (xp - st["e"])); st["pos"] = 0
    def vig(k0, k1):
        for j in range(k0, k1):
            p = st["pos"]
            if p == 0 or np.isnan(m[j, 0]) or stop is None: continue
            s = st["e"] - p * stop; ob = st["e"] + p * tgt
            adv = m[j, 2] if p == 1 else m[j, 1]; fav = m[j, 1] if p == 1 else m[j, 2]
            if p * (adv - s) <= 0: cerrar((min(s, m[j, 0]) if p == 1 else max(s, m[j, 0])) - p * SLIP); return
            if p * (fav - ob) >= TICK: cerrar(max(ob, m[j, 0]) if p == 1 else min(ob, m[j, 0])); return
    prev = None
    for k in range(5, nb - 1, 6):
        kk = 5 * (k + 1)
        if st["pos"] and prev is not None: vig(prev, kk)
        cl, px = b[k, 3], b[k + 1, 0]
        if st["pos"] == 1 and cl < max(ub[k], tw[k]): cerrar(px - SLIP)
        elif st["pos"] == -1 and cl > min(lb[k], tw[k]): cerrar(px + SLIP)
        if st["pos"] == 0 and (cl > ub[k] or cl < lb[k]):
            p = 1 if cl > ub[k] else -1; st.update(pos=p, e=px + p * SLIP)
        prev = kk
    if st["pos"]:
        fk = 5 * (nb - 1); vig(prev, fk)
        if st["pos"]: cerrar(b[nb - 1, 0] - st["pos"] * SLIP)
    return [r * PV - 2 * FIJO for r in res]

df = cargar()
for nombre, cfg in SES.items():
    S = [(a, m) for a, m in sesiones(df, cfg["h"], cfg["nb"]) if a.dayofweek in cfg["dias"]]
    for stop, tgt in ((50.0, 100.0), (25.0, 50.0), (None, None)):
        rows, hist, pc = [], [], None
        for a, m in S:
            b = b5(m, cfg["nb"]); full = not np.isnan(b[:, 3]).any()
            if full and len(hist) >= 14 and pc is not None:
                fecha = (a + pd.Timedelta(days=1)).date() if nombre == "ASIA" else a.date()
                rows += [(pd.Timestamp(fecha), x) for x in dia(m, b, np.mean(hist[-14:], axis=0), pc, cfg["nb"], stop, tgt)]
            if full: hist.append(np.abs(b[:, 3] / b[0, 0] - 1)); pc = b[-1, 3]
        d = pd.DataFrame(rows, columns=["date", "net"]); x = d.net.to_numpy()
        per = []
        for p, a_, b_ in PARTS:
            y = d[(d.date >= a_) & (d.date <= b_)].net
            per.append(f"{p} {y.mean():+.2f} ({len(y)})")
        yr = d.groupby(d.date.dt.year).net.sum()
        print(f"NQ {nombre:8s} | {f'stop {stop:.0f} / obj {tgt:.0f}' if stop else 'sin stop ni obj'} | {' '.join(per)} | acierto {100*(x>0).mean():.0f}% | total {x.sum():.0f} DD {dd(x):.0f} | años+ {(yr>0).sum()}/{len(yr)}", flush=True)
