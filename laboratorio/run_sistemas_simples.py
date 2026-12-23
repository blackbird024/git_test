"""Sistemas sencillos y automatizables (petición del usuario, 23-dic-2026).

INTRADÍA (NQ 1 min, 1 MNQ, coste base; valen para cuentas de fondeo):
  S1 Zona de ruido, reglas originales (strategies/noise.py, sin tocar). Nuevo: periodo FORWARD 2026-10-03 → 2026-12-22,
     datos que nunca se habían usado.
  S2 Momentum de la última media hora (Gao, Han, Li y Zhou 2018): a las 15:30 ET se entra a favor de
     (a) la variación cierre de ayer → 10:00, o (b) la variación apertura → 15:30. Salida 15:59. Sin stop.
  S3 Ruptura del rango de la primera hora (9:30-10:30): primer cierre de 1 min fuera del rango → entrada a mercado en
     el minuto siguiente; stop en el otro lado (a) o en la mitad del rango (b); sin objetivo; salida 15:59. 1 por día.
DIARIO (NQ diario Databento 2010-2026, 1 MNQ, solo largos; NO valen para cuentas de fondeo):
  S4 Tendencia: comprado mientras el cierre > media de 200 días.
  S5 Rebote corto (Connors): RSI(2) < 10 → compra al cierre; vende al cierre > media de 5. (a) con filtro cierre >
     media 200, (b) sin filtro.
  S6 Fin de mes: compra al cierre del penúltimo día hábil del mes, vende al cierre del 3.er día hábil del siguiente.

Regla de paso del laboratorio: dev > 0 y val > 0 con n_val >= 30. La prueba (2025-26) se mira después.
"""
import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from backtests.intraday import Order, run                   # noqa: E402
from data.loaders import sessions                           # noqa: E402
from execution_costs.costs import mnq                       # noqa: E402
from strategies.noise import noise_trades                   # noqa: E402

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "experiments" / (datetime.now().strftime("%Y%m%d_%H%M%S") + "_sistemas_simples")
FAR = 1e9

P_INTRA = [("dev", "2018-01-01", "2021-12-31"), ("val", "2022-01-01", "2024-12-31"),
           ("test", "2025-01-01", "2026-10-02"), ("fwd", "2026-10-03", "2026-12-31")]
P_DIA = [("dev", "2010-01-01", "2016-12-31"), ("val", "2017-01-01", "2021-12-31"), ("test", "2022-01-01", "2026-12-31")]


def resumen(df, parts, col="net"):
    filas = {}
    for name, a, b in parts:
        x = df[(df["date"] >= pd.Timestamp(a)) & (df["date"] <= pd.Timestamp(b))][col].to_numpy()
        if len(x) == 0:
            filas[name] = dict(n=0)
            continue
        g, p = x[x > 0].sum(), -x[x <= 0].sum()
        filas[name] = dict(n=int(len(x)), gana=round(100 * (x > 0).mean(), 1), media=round(x.mean(), 2),
                           total=round(x.sum(), 0), pf=round(g / p, 2) if p > 0 else None)
    filas["pasa"] = bool(filas["dev"].get("media", -1) > 0 and filas["val"].get("media", -1) > 0
                         and filas["val"].get("n", 0) >= 30)
    return filas


def fills_df(fills, c):
    d = pd.DataFrame([f.as_dict() for f in fills])
    d["date"] = pd.to_datetime(d["date"])
    d["net"] = d["gross_pts"] * c.point_value - 2 * c.fixed_per_side
    return d


# ── Estrategias intradía ────────────────────────────────────────────────────────────────────────────
def s2(s, ctx, modo):
    m, pc = s.m, ctx.get("pc", {}).get(s.date)
    if s.close_min < 390 or pc is None:
        return None
    c = m[:360, 3]
    if modo == "a":
        ref = m[:30, 3][~np.isnan(m[:30, 3])]
        if not len(ref):
            return None
        r = ref[-1] / pc - 1
    else:
        o = m[:, 0][~np.isnan(m[:, 0])]
        cc = c[~np.isnan(c)]
        if not len(o) or not len(cc):
            return None
        r = cc[-1] / o[0] - 1
    if r == 0:
        return None
    side = 1 if r > 0 else -1
    return Order(side, "market", 360, -side * FAR, None, 389, tag="S2" + modo)


def s3(s, ctx, modo):
    m = s.m
    if s.close_min < 390:
        return None
    h, l = np.nanmax(m[:60, 1]), np.nanmin(m[:60, 2])
    if not np.isfinite(h) or not np.isfinite(l) or h <= l:
        return None
    for k in range(60, 388):
        cl = m[k, 3]
        if np.isnan(cl):
            continue
        if cl > h or cl < l:
            side = 1 if cl > h else -1
            stop = (l if side == 1 else h) if modo == "a" else (h + l) / 2
            return Order(side, "market", k + 1, stop, None, 389, tag="S3" + modo)
    return None


# ── Sistemas diarios ────────────────────────────────────────────────────────────────────────────────
def diario():
    d = pd.read_pickle(ROOT.parent / "alpaca" / ".lab_cache" / "databento_nq_1d_2010_2026.pkl")
    d.index = d.index.tz_localize(None) if d.index.tz is not None else d.index
    d = d[d.index.dayofweek < 5].copy()
    d = d[d["volume"] > 1000]
    roll = d["instrument_id"].ne(d["instrument_id"].shift())
    roll.iloc[0] = False
    # cambio diario en puntos sin el salto del vencimiento: el día del cambio solo cuenta apertura → cierre
    d["dp"] = np.where(roll, d["close"] - d["open"], d["close"].diff())
    d["adj"] = d["dp"].fillna(0).cumsum()           # serie ajustada (solo para indicadores)
    a = d["adj"] + d["close"].iloc[-1] - d["adj"].iloc[-1]
    d["sma200"] = a.rolling(200).mean()
    d["sma5"] = a.rolling(5).mean()
    delta = a.diff()
    up = delta.clip(lower=0).ewm(alpha=1 / 2, adjust=False).mean()
    dn = (-delta.clip(upper=0)).ewm(alpha=1 / 2, adjust=False).mean()
    d["rsi2"] = 100 - 100 / (1 + up / dn.replace(0, np.nan))
    d["a"] = a
    return d


def trades_diarios(d, entra, sale):
    """entra(i), sale(i, i_entrada) se evalúan al cierre del día i; la operación cobra dp de los días siguientes."""
    c = mnq("base")
    coste = c.round_trip_usd()
    out, pos, ie = [], False, None
    dp = d["dp"].to_numpy()
    idx = d.index
    for i in range(len(d)):
        if pos and sale(i, ie):
            pts = dp[ie + 1:i + 1].sum()
            out.append(dict(date=idx[ie], salida=idx[i], dias=i - ie, pts=pts, net=pts * c.point_value - coste))
            pos = False
        elif not pos and entra(i):
            pos, ie = True, i
    return pd.DataFrame(out)


def main():
    OUT.mkdir(parents=True)
    res = {}
    c = mnq("base")
    S = [s for s in sessions() if s.date.year >= 2018]
    print("sesiones", len(S), S[0].date, S[-1].date, flush=True)

    res["S1 zona de ruido"] = resumen(fills_df(noise_trades(S, c), c), P_INTRA)
    pc, prev = {}, None
    for s in S:
        if prev is not None:
            pc[s.date] = prev
        ok = s.m[:, 3][~np.isnan(s.m[:, 3])]
        prev = ok[-1] if len(ok) else prev
    for modo in "ab":
        res[f"S2{modo} última media hora"] = resumen(fills_df(run(S, s2, c, ctx={"pc": pc}, modo=modo), c), P_INTRA)
        res[f"S3{modo} ruptura 1.ª hora"] = resumen(fills_df(run(S, s3, c, modo=modo), c), P_INTRA)

    d = diario()
    C, s200, s5, rsi = d["a"].to_numpy(), d["sma200"].to_numpy(), d["sma5"].to_numpy(), d["rsi2"].to_numpy()
    res["S4 tendencia media 200"] = resumen(trades_diarios(d, lambda i: C[i] > s200[i], lambda i, e: C[i] < s200[i]), P_DIA)
    res["S5a rebote RSI2 + media 200"] = resumen(trades_diarios(
        d, lambda i: rsi[i] < 10 and C[i] > s200[i], lambda i, e: C[i] > s5[i]), P_DIA)
    res["S5b rebote RSI2 sin filtro"] = resumen(trades_diarios(
        d, lambda i: rsi[i] < 10 and np.isfinite(s200[i]), lambda i, e: C[i] > s5[i]), P_DIA)
    ym = pd.Series(d.index.to_period("M"), index=range(len(d)))
    pos_mes = ym.groupby(ym).cumcount().to_numpy()                       # 0 = primer día hábil
    rest = (ym.groupby(ym).cumcount(ascending=False)).to_numpy()         # 0 = último día hábil
    res["S6 fin de mes"] = resumen(trades_diarios(d, lambda i: rest[i] == 1 and np.isfinite(s200[i]),
                                                  lambda i, e: pos_mes[i] == 2 and i > e), P_DIA)
    # Referencia: comprar y mantener 1 MNQ (sin costes de vencimiento)
    bh = {}
    for name, a, b in P_DIA:
        x = d.loc[a:b, "dp"].iloc[1:].sum() * c.point_value
        bh[name] = round(x, 0)
    res["Referencia comprar y mantener (total $)"] = bh

    (OUT / "resultados.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))
    (OUT / "manifest.json").write_text(json.dumps(dict(script=Path(__file__).name, coste="MNQ base",
                                                       intradia=P_INTRA, diario=P_DIA), indent=1))
    for k, v in res.items():
        print(k)
        for p, r in v.items():
            print("   ", p, r)
    print(OUT)


if __name__ == "__main__":
    main()
