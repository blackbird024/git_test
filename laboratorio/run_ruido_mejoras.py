"""Mejoras de la zona de ruido con stop (petición del usuario, 23-dic-2026). Reglas fijadas ANTES de ver resultados:

Factores (24 variantes = 6 stops × 2 límites diarios × 2 medias):
  1. Stop: 50 pts fijos (base) · 0,20 / 0,30 / 0,40 % del precio de entrada · 0,5 / 0,75 × ruido de la hora de entrada
     (en % del precio, el mismo sigma de la banda).
  2. Máximo de stops por día: sin límite (base) · tras 2 stops no se abren más operaciones ese día.
  3. Media para la salida: media de (máx+mín+cierre)/3 de velas de 5 min (base) · VWAP de la sesión (velas de 1 min).

Selección (solo con desarrollo 2018-21 + validación 2022-24, coste base, 1 MNQ):
  - debe ganar en desarrollo y en validación;
  - entre las que lo cumplen, se elige la de mayor cociente (ganancia total dev+val) / |peor drawdown dev+val|.
La elegida y la base se miden UNA vez en prueba (2025-01-01 → 2026-10-02) y forward (2026-10-03 → 2026-12-22),
y se simulan APEX / Topstep 50K como en run_ruido_stop.py.
"""
import json
import sys
from datetime import datetime
from itertools import product
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from backtests.intraday import Fill                       # noqa: E402
from data.loaders import bars5, sessions                  # noqa: E402
from execution_costs.costs import mnq                     # noqa: E402
from risk.topstep import Rules, attempt                   # noqa: E402
from run_ruido_stop import apex                           # noqa: E402

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "experiments" / (datetime.now().strftime("%Y%m%d_%H%M%S") + "_ruido_mejoras")
PARTS = [("dev", "2018-01-01", "2021-12-31"), ("val", "2022-01-01", "2024-12-31"),
         ("test", "2025-01-01", "2026-10-02"), ("fwd", "2026-10-03", "2026-12-31")]
STOPS = [("pts", 50), ("pct", 0.20), ("pct", 0.30), ("pct", 0.40), ("ruido", 0.5), ("ruido", 0.75)]


def correr(S, c, stop, max_stops, media, lookback=14, step=6):
    out, hist, pc = [], [], None
    for s in S:
        b = bars5(s)
        full = len(b) == 78 and not np.isnan(b[:, 3]).any()
        if full and len(hist) >= lookback and pc is not None:
            out += _day(s, b, np.mean(hist[-lookback:], axis=0), pc, c, step, stop, max_stops, media)
        if full:
            hist.append(np.abs(b[:, 3] / b[0, 0] - 1))
        last = b[~np.isnan(b[:, 3])]
        pc = last[-1, 3] if len(last) else pc
    return out


def _day(s, b, sigma, pc, c, step, stop_def, max_stops, media):
    o = b[0, 0]
    ub, lb = max(o, pc) * (1 + sigma), min(o, pc) * (1 - sigma)
    m = s.m
    if media == "twap":
        mm = np.cumsum((b[:, 1] + b[:, 2] + b[:, 3]) / 3) / np.arange(1, 79)
    else:                                                   # VWAP de 1 min, leído al cierre de cada vela de 5 min
        typ = np.nan_to_num((m[:390, 1] + m[:390, 2] + m[:390, 3]) / 3)
        vol = np.nan_to_num(m[:390, 4])
        cv, cpv = np.cumsum(vol), np.cumsum(typ * vol)
        idx = np.arange(4, 390, 5)
        mm = np.where(cv[idx] > 0, cpv[idx] / np.maximum(cv[idx], 1e-9), np.nan)
        mm = pd.Series(mm).ffill().fillna(o).to_numpy()
    slip = c.slip
    st = dict(pos=0, entry=0.0, ek=0, stop=np.nan, mae=0.0, nstops=0)
    fills = []

    def cerrar(xk, xp, why):
        f = Fill(s.date, st["pos"], st["ek"], st["entry"], st["stop"], np.nan, xk, xp, why, np.nan,
                 st["pos"] * (xp - st["entry"]), "noise_mej")
        fills.append((f, st["mae"]))
        if why == "stop":
            st["nstops"] += 1
        st["pos"] = 0

    def vigilar(k0, k1):
        for j in range(k0, k1):
            p = st["pos"]
            if p == 0 or np.isnan(m[j, 0]):
                continue
            adv = m[j, 2] if p == 1 else m[j, 1]
            if p * (adv - st["stop"]) <= 0:
                px = (min(st["stop"], m[j, 0]) if p == 1 else max(st["stop"], m[j, 0])) - p * slip
                st["mae"] = min(st["mae"], p * (px - st["entry"]))
                cerrar(j, px, "stop")
                return
            st["mae"] = min(st["mae"], p * (adv - st["entry"]))

    prev_k = None
    for k in range(step - 1, 77, step):
        if st["pos"] and prev_k is not None:
            vigilar(prev_k, 5 * (k + 1))
        cl, px = b[k, 3], b[k + 1, 0]
        if st["pos"] == 1 and cl < max(ub[k], mm[k]):
            cerrar(5 * (k + 1), px - slip, "regla")
        elif st["pos"] == -1 and cl > min(lb[k], mm[k]):
            cerrar(5 * (k + 1), px + slip, "regla")
        puede = max_stops is None or st["nstops"] < max_stops
        if st["pos"] == 0 and puede and (cl > ub[k] or cl < lb[k]):
            p = 1 if cl > ub[k] else -1
            e = px + p * slip
            kind, v = stop_def
            dist = v if kind == "pts" else e * v / 100 if kind == "pct" else e * sigma[k] * v
            st.update(pos=p, entry=e, ek=5 * (k + 1), mae=0.0, stop=e - p * dist)
        prev_k = 5 * (k + 1)
    if st["pos"]:
        vigilar(prev_k, 385)
    if st["pos"]:
        cerrar(385, b[77, 0] - st["pos"] * slip, "cierre")
    return fills


def tabla(fl, c):
    d = pd.DataFrame([dict(date=pd.Timestamp(f.date), gross=f.gross_pts * c.point_value, mae=mae * c.point_value,
                           why=f.reason) for f, mae in fl])
    d["net"] = d["gross"] - 2 * c.fixed_per_side
    return d


def dd(x):
    eq = np.cumsum(x)
    return float((eq - np.maximum.accumulate(np.maximum(eq, 0))).min()) if len(x) else 0.0


def racha(x):
    r = best = 0
    for v in x:
        r = r + 1 if v <= 0 else 0
        best = max(best, r)
    return best


def medir(d):
    r = {}
    for name, a, b in PARTS:
        x = d[(d.date >= a) & (d.date <= b)]["net"].to_numpy()
        g, p = x[x > 0].sum(), -x[x <= 0].sum()
        r[name] = dict(n=len(x), media=round(float(x.mean()), 2), total=round(float(x.sum())), pf=round(float(g / p), 2),
                       dd=round(dd(x)))
    dv = d[d.date <= "2024-12-31"]["net"].to_numpy()
    r["devval_total"], r["devval_dd"], r["devval_racha"] = round(float(dv.sum())), round(dd(dv)), racha(dv)
    r["pasa"] = bool(r["dev"]["media"] > 0 and r["val"]["media"] > 0)
    r["score"] = round(r["devval_total"] / abs(r["devval_dd"]), 2) if r["devval_dd"] else None
    return r


def cuentas(d, cal, c, n=1):
    R = Rules.load()
    by = {x: [] for x in cal}
    for r in d.itertuples():
        by[r.date].append((n * r.net, n * (r.mae - 2 * c.fixed_per_side)))
    days = [by[x] for x in cal]
    res = {}
    for lab, a in (("2022-2026", "2022-01-01"), ("2018-2026", "2018-01-01")):
        idx = [i for i, x in enumerate(cal) if x >= pd.Timestamp(a)][:-60]
        for cta, fn in (("APEX", apex), ("Topstep", lambda dd_: attempt(dd_, R))):
            rr = pd.DataFrame([fn(days[i:]) for i in idx], columns=["res", "dias"])
            res[f"{cta} {lab}"] = dict(aprueba=round(100 * (rr.res == "aprobado").mean(), 1),
                                       pierde=round(100 * (rr.res == "suspendido").mean(), 1),
                                       dias=float(rr[rr.res == "aprobado"].dias.median()))
    return res


def main():
    OUT.mkdir(parents=True)
    c = mnq("base")
    S = [s for s in sessions() if s.date.year >= 2018]
    cal = [pd.Timestamp(s.date) for s in S]
    filas, datos = [], {}
    for stop, ms, med in product(STOPS, (None, 2), ("twap", "vwap")):
        name = f"{stop[0]} {stop[1]} | máx stops {ms or '—'} | {med}"
        d = tabla(correr(S, c, stop, ms, med), c)
        datos[name] = d
        r = medir(d)
        filas.append(dict(variante=name, **{f"{p}_media": r[p]["media"] for p, *_ in PARTS[:2]},
                          devval_total=r["devval_total"], devval_dd=r["devval_dd"], devval_racha=r["devval_racha"],
                          pasa=r["pasa"], score=r["score"], _r=r))
        print(name, "| dev", r["dev"]["media"], "val", r["val"]["media"], "| total", r["devval_total"],
              "dd", r["devval_dd"], "racha", r["devval_racha"], "score", r["score"], flush=True)
    t = pd.DataFrame(filas)
    base = "pts 50 | máx stops — | twap"
    elegida = t[t.pasa].sort_values("score", ascending=False).iloc[0]["variante"]
    print("\nELEGIDA (solo con dev+val):", elegida)
    final = {}
    for name in dict.fromkeys([base, elegida]):
        r = t.set_index("variante").loc[name, "_r"]
        d = datos[name]
        x = d["net"].to_numpy()
        final[name] = dict(periodos={p: r[p] for p, *_ in PARTS}, peor_op=round(float(x.min())), max_dd=round(dd(x)),
                           peor_racha=racha(x), anos_pos=f"{int((d.groupby(d.date.dt.year).net.sum() > 0).sum())}/9",
                           cuentas_1mnq=cuentas(d, cal, c))
        print("\n", name, json.dumps(final[name], ensure_ascii=False))
    t.drop(columns="_r").to_csv(OUT / "variantes.csv", index=False)
    (OUT / "final.json").write_text(json.dumps(dict(elegida=elegida, base=base, final=final), indent=1, ensure_ascii=False))
    print(OUT)


if __name__ == "__main__":
    main()
