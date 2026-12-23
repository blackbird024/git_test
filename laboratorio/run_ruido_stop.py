"""Zona de ruido con stop de protección + simulación de cuentas de fondeo (petición del usuario, 23-dic-2026).

Hipótesis anotada en el diario el 9-oct ("zona de ruido con stop de protección"). Reglas originales de
strategies/noise.py sin cambios + un stop fijo en puntos desde la entrada, comprobado minuto a minuto con las velas de
1 min (si la apertura ya lo ha saltado, se ejecuta en la apertura). Tras un stop se puede volver a entrar en la
siguiente decisión de 30 min, igual que tras una salida normal. Stops: 30, 50, 75, 100, 150 puntos y sin stop.

Cuentas (con 1 y 2 MNQ, intentos desde cada día de 2022-2026 y de 2018-2026):
- Topstep 50K Combine: motor risk/topstep.py y config/CONFIG_RIESGO.yaml (objetivo 3.000, MLL 2.000 fin de día, DLL
  1.000, consistencia 55 %, límite personal 300 $/día).
- APEX 50K evaluación (SUPUESTOS, no verificados): objetivo 3.000 $, drawdown 2.500 $ que sigue al máximo saldo y deja
  de subir en 50.100 $, sin límite diario ni consistencia en la evaluación. El máximo se aproxima con el saldo tras cada
  operación cerrada (no con el flotante a favor): es algo optimista.
"""
import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from backtests.intraday import Fill                       # noqa: E402
from data.loaders import bars5, sessions                  # noqa: E402
from execution_costs.costs import mnq                     # noqa: E402
from risk.topstep import Rules, attempt                   # noqa: E402

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "experiments" / (datetime.now().strftime("%Y%m%d_%H%M%S") + "_ruido_stop")
PARTS = [("dev", "2018-01-01", "2021-12-31"), ("val", "2022-01-01", "2024-12-31"),
         ("test", "2025-01-01", "2026-10-02"), ("fwd", "2026-10-03", "2026-12-31")]


def noise_stop(sessions_, c, stop_pts=None, lookback=14, step=6):
    out, hist, pc = [], [], None
    for s in sessions_:
        b = bars5(s)
        full = len(b) == 78 and not np.isnan(b[:, 3]).any()
        if full and len(hist) >= lookback and pc is not None:
            out += _day(s, b, np.mean(hist[-lookback:], axis=0), pc, c, step, stop_pts)
        if full:
            hist.append(np.abs(b[:, 3] / b[0, 0] - 1))
        last = b[~np.isnan(b[:, 3])]
        pc = last[-1, 3] if len(last) else pc
    return out


def _day(s, b, sigma, pc, c, step, stop_pts):
    o = b[0, 0]
    ub, lb = max(o, pc) * (1 + sigma), min(o, pc) * (1 - sigma)
    typ = (b[:, 1] + b[:, 2] + b[:, 3]) / 3
    twap = np.cumsum(typ) / np.arange(1, 79)
    slip, m = c.slip, s.m
    fills, pos, entry, ek, stop, mae = [], 0, 0.0, 0, np.nan, 0.0

    def cerrar(xk, xp, why):
        nonlocal pos
        f = Fill(s.date, pos, ek, entry, stop, np.nan, xk, xp, why, np.nan, pos * (xp - entry), "noise_stop")
        fills.append((f, mae))
        pos = 0

    def vigilar(k0, k1):
        """Minutos [k0, k1): stop y peor excursión."""
        nonlocal mae
        for j in range(k0, k1):
            if pos == 0 or np.isnan(m[j, 0]):
                continue
            adv = m[j, 2] if pos == 1 else m[j, 1]
            if stop_pts is not None and pos * (adv - stop) <= 0:
                px = (min(stop, m[j, 0]) if pos == 1 else max(stop, m[j, 0])) - pos * slip
                mae = min(mae, pos * (px - entry))
                cerrar(j, px, "stop")
                return
            mae = min(mae, pos * (adv - entry))

    prev_k = None
    for k in range(step - 1, 77, step):
        if pos and prev_k is not None:
            vigilar(prev_k, 5 * (k + 1))
        cl, px = b[k, 3], b[k + 1, 0]
        if pos == 1 and cl < max(ub[k], twap[k]):
            cerrar(5 * (k + 1), px - slip, "regla")
        elif pos == -1 and cl > min(lb[k], twap[k]):
            cerrar(5 * (k + 1), px + slip, "regla")
        if pos == 0 and (cl > ub[k] or cl < lb[k]):
            pos = 1 if cl > ub[k] else -1
            entry, ek, mae = px + pos * slip, 5 * (k + 1), 0.0
            stop = entry - pos * stop_pts if stop_pts is not None else np.nan
        prev_k = 5 * (k + 1)
    if pos:
        vigilar(prev_k, 385)
    if pos:
        cerrar(385, b[77, 0] - pos * slip, "cierre")
    return fills


def tabla(fl, c):
    d = pd.DataFrame([dict(date=pd.Timestamp(f.date), gross=f.gross_pts * c.point_value, mae=mae * c.point_value,
                           why=f.reason) for f, mae in fl])
    d["net"] = d["gross"] - 2 * c.fixed_per_side
    return d


def resumen(d):
    r = {}
    for name, a, b in PARTS:
        x = d[(d.date >= a) & (d.date <= b)]["net"].to_numpy()
        g, p = x[x > 0].sum(), -x[x <= 0].sum()
        r[name] = dict(n=len(x), media=round(float(x.mean()), 2), pf=round(float(g / p), 2))
    eq = d["net"].cumsum().to_numpy()
    r["peor_op"] = round(float(d["net"].min()))
    r["max_dd"] = round(float((eq - np.maximum.accumulate(np.maximum(eq, 0))).min()))
    r["anos_pos"] = f"{int((d.groupby(d.date.dt.year).net.sum() > 0).sum())}/{d.date.dt.year.nunique()}"
    r["stops_pct"] = round(100 * float((d.why == "stop").mean()), 1)
    r["pasa"] = bool(r["dev"]["media"] > 0 and r["val"]["media"] > 0)
    return r


def apex(days, target=3000, dd=2500, lock=50100, start=50000, max_days=250):
    bal, peak = start, start
    for n, trades in enumerate(days[:max_days], start=1):
        thr = min(peak - dd, lock)
        for pnl, mae in trades:
            if bal + mae <= thr:
                return "suspendido", n
            bal += pnl
            peak = max(peak, bal)
            thr = min(peak - dd, lock)
            if bal <= thr:
                return "suspendido", n
        if bal - start >= target:
            return "aprobado", n
    return "sin_resolver", min(len(days), max_days)


def main():
    OUT.mkdir(parents=True)
    c = mnq("base")
    S = [s for s in sessions() if s.date.year >= 2018]
    cal = [pd.Timestamp(s.date) for s in S]
    R = Rules.load()
    res, sims = {}, []
    for sp in (None, 30, 50, 75, 100, 150):
        name = "sin stop" if sp is None else f"stop {sp} pts"
        d = tabla(noise_stop(S, c, sp), c)
        res[name] = resumen(d)
        print(name, res[name], flush=True)
        fixed = 2 * c.fixed_per_side
        for n in (1, 2):
            by = {x: [] for x in cal}
            for r in d.itertuples():
                by[r.date].append((n * r.net, n * (r.mae - fixed)))
            days = [by[x] for x in cal]
            for lab, a in (("2022-2026", "2022-01-01"), ("2018-2026", "2018-01-01")):
                idx = [i for i, x in enumerate(cal) if x >= pd.Timestamp(a)][:-60]
                for cuenta, fn in (("Topstep", lambda dd: attempt(dd, R)), ("APEX", apex)):
                    rr = pd.DataFrame([fn(days[i:]) for i in idx], columns=["res", "dias"])
                    ok = rr[rr.res == "aprobado"]
                    sims.append(dict(stop=name, mnq=n, periodo=lab, cuenta=cuenta,
                                     aprueba=round(100 * (rr.res == "aprobado").mean(), 1),
                                     pierde=round(100 * (rr.res == "suspendido").mean(), 1),
                                     dias_aprobar=float(ok.dias.median()) if len(ok) else None))
    sims = pd.DataFrame(sims)
    (OUT / "resultados.json").write_text(json.dumps(res, indent=1, ensure_ascii=False, default=float))
    sims.to_csv(OUT / "cuentas.csv", index=False)
    pd.set_option("display.width", 200, "display.max_rows", 200)
    print(sims.to_string(index=False))
    print(OUT)


if __name__ == "__main__":
    main()
