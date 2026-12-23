"""Zona de ruido en ORO (MGC, GC.v.0 por volumen, 11,45 $; stop 10 $ = 100 $ por MGC, como 50 pts en MNQ) y cartera NQ + oro (petición del usuario, 23-dic-2026). Fijado antes de ver resultados:

- Mismas reglas que la base de NQ (strategies/noise.py vía run_ruido_stop.noise_stop): banda de 14 días, decisión cada
  30 min, salida por banda/media del día o 15:55, sin cambiar nada.
- Stop en ES: 12,5 pts (≈ 50 pts de NQ ÷ 4, relación de precios NQ/ES de los últimos años) y, como control, sin stop.
- MES: 5 $/pt, tick 0,25, mismos costes fijos y deslizamiento base que MNQ (2 ticks/lado, 0,75 $/lado) — provisionales.
- Cartera: 1 MNQ (stop 50) + 1 MES (stop 12,5), operaciones juntas día a día.
Se mide por periodos (dev/val/test/fwd), años, meses positivos, peor racha, y APEX/Topstep 50K con la cartera.
"""
import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import data.loaders as L                                   # noqa: E402
from execution_costs.costs import FutCost, mnq             # noqa: E402
from risk.topstep import Rules, attempt                    # noqa: E402
from run_ruido_stop import apex, noise_stop, tabla         # noqa: E402

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "experiments" / (datetime.now().strftime("%Y%m%d_%H%M%S") + "_ruido_oro")
PARTS = [("dev", "2018-01-01", "2021-12-31"), ("val", "2022-01-01", "2024-12-31"),
         ("test", "2025-01-01", "2026-10-02"), ("fwd", "2026-10-03", "2026-12-31")]


def oro_sessions():
    df = pd.read_pickle(ROOT.parent / "alpaca" / ".lab_cache" / "databento_gc_1m_2018_2026.pkl")
    df = df[df["symbol"] == "GC.v.0"][["open", "high", "low", "close", "volume", "instrument_id"]]
    df.index = df.index.tz_convert(L.ET)
    L.CACHE = ROOT / "data" / "cache_gc"
    L.nq_1m = lambda: df
    L.sessions.cache_clear()
    return L.sessions()


def medir(d):
    r = {}
    for name, a, b in PARTS:
        x = d[(d.date >= a) & (d.date <= b)]["net"].to_numpy()
        g, p = x[x > 0].sum(), -x[x <= 0].sum()
        r[name] = dict(n=len(x), media=round(float(x.mean()), 2), total=round(float(x.sum())), pf=round(float(g / p), 2))
    day = d.groupby("date")["net"].sum()
    eq = day.cumsum().to_numpy()
    mes = d.groupby(d.date.dt.to_period("M"))["net"].sum()
    yr = d.groupby(d.date.dt.year)["net"].sum()
    r.update(max_dd=round(float((eq - np.maximum.accumulate(np.maximum(eq, 0))).min())),
             meses_pos=f"{int((mes > 0).sum())}/{len(mes)}", anos=dict(yr.round(0).astype(int)),
             pasa=bool(r["dev"]["media"] > 0 and r["val"]["media"] > 0))
    return r, mes


def cuentas(d, cal):
    R = Rules.load()
    by = {x: [] for x in cal}
    for r in d.itertuples():
        by[r.date].append((r.net, r.mae - r.fijo))
    days = [by[x] for x in cal]
    out = {}
    for lab, a in (("2022-2026", "2022-01-01"), ("2018-2026", "2018-01-01")):
        idx = [i for i, x in enumerate(cal) if x >= pd.Timestamp(a)][:-60]
        for cta, fn in (("APEX", apex), ("Topstep", lambda z: attempt(z, R))):
            rr = pd.DataFrame([fn(days[i:]) for i in idx], columns=["res", "dias"])
            out[f"{cta} {lab}"] = dict(aprueba=round(100 * (rr.res == "aprobado").mean(), 1),
                                       pierde=round(100 * (rr.res == "suspendido").mean(), 1),
                                       dias=float(rr[rr.res == "aprobado"].dias.median()))
    return out


def main():
    OUT.mkdir(parents=True)
    cn = mnq("base")
    ce = FutCost(point_value=10.0, tick=0.1, fixed_per_side=cn.fixed_per_side, slip_ticks=cn.slip_ticks)
    SN = [s for s in L.sessions() if s.date.year >= 2018]
    nq = tabla(noise_stop(SN, cn, 50), cn).assign(fijo=2 * cn.fixed_per_side, mkt="NQ")
    SE = [s for s in oro_sessions() if s.date.year >= 2018]
    print("sesiones oro", len(SE), SE[0].date, SE[-1].date, flush=True)
    es = tabla(noise_stop(SE, ce, 10.0), ce).assign(fijo=2 * ce.fixed_per_side, mkt="ORO")
    es0 = tabla(noise_stop(SE, ce, None), ce).assign(fijo=2 * ce.fixed_per_side, mkt="ORO")
    cart = pd.concat([nq, es]).sort_values("date", kind="stable")
    res, meses = {}, {}
    for name, d in (("NQ 1 MNQ stop 50", nq), ("ORO 1 MGC stop 10", es), ("ORO 1 MGC sin stop", es0),
                    ("Cartera 1 MNQ + 1 MGC", cart)):
        res[name], meses[name] = medir(d)
        print(name, json.dumps(res[name], ensure_ascii=False, default=int), flush=True)
    mn, me = meses["NQ 1 MNQ stop 50"], meses["ORO 1 MGC stop 10"]
    j = pd.concat([mn, me], axis=1, keys=["nq", "es"]).fillna(0)
    res["correlacion_mensual_NQ_ORO"] = round(float(j.nq.corr(j.es)), 2)
    res["meses_NQ_negativo_ORO_positivo"] = f"{int(((j.nq < 0) & (j.es > 0)).sum())}/{int((j.nq < 0).sum())}"
    cal = sorted(set(pd.Timestamp(s.date) for s in SN) | set(pd.Timestamp(s.date) for s in SE))
    for name, d in (("NQ 1 MNQ stop 50", nq), ("Cartera 1 MNQ + 1 MGC", cart)):
        res[name]["cuentas"] = cuentas(d, cal)
        print(name, res[name]["cuentas"], flush=True)
    print("correlación mensual", res["correlacion_mensual_NQ_ORO"], "| meses NQ<0 con ORO>0", res["meses_NQ_negativo_ORO_positivo"])
    (OUT / "resultados.json").write_text(json.dumps(res, indent=1, ensure_ascii=False, default=int))
    print(OUT)


if __name__ == "__main__":
    main()
