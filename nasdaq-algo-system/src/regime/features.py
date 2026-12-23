"""Variables de régimen por sesión con velas de 5 min (RTH), sin información futura.
EMA20/50 y ADX(14) son continuos entre sesiones, pero se reinician en cada cambio de contrato (precios sin ajustar).
Las estadísticas históricas (percentiles de volatilidad, mediana de |rendimiento| por hora, volumen relativo) usan
solo las `hist_n` sesiones anteriores."""
from __future__ import annotations

import numpy as np

from src.indicators.core import adx, ema
from src.regime.classifier import RegimeParams, classify, realized_vol
from src.strategies.vwap import vwap_context


def to5(m):
    b = m.reshape(78, 5, 5)
    return b[:, 0, 0], b[:, :, 1].max(1), b[:, :, 2].min(1), b[:, -1, 3], b[:, :, 4].sum(1)


def build(days: dict, hist_n: int = 60, p: RegimeParams = RegimeParams()) -> dict:
    keys = [d for d, x in days.items() if x["n"] == 390 and not np.isnan(x["m"][:, 3]).any()]
    B = {d: to5(days[d]["m"]) for d in keys}
    out = {}
    # series continuas por contrato para EMA/ADX
    segs, cur, last_ins = [], [], None
    for d in keys:
        ins = days[d]["instrument_id"]
        if last_ins is not None and ins != last_ins:
            segs.append(cur); cur = []
        cur.append(d); last_ins = ins
    segs.append(cur)
    ema20, ema50, adxv = {}, {}, {}
    for seg in segs:
        o = np.concatenate([B[d][0] for d in seg]); h = np.concatenate([B[d][1] for d in seg])
        l = np.concatenate([B[d][2] for d in seg]); c = np.concatenate([B[d][3] for d in seg])
        e20, e50, (a, _, _) = ema(c, 20), ema(c, 50), adx(h, l, c, 14)
        for j, d in enumerate(seg):
            sl = slice(78 * j, 78 * j + 78)
            ema20[d], ema50[d], adxv[d] = e20[sl], e50[sl], a[sl]
            if j < 2:                                 # calentamiento tras el cambio de contrato
                adxv[d] = np.full(78, np.nan)
    rv_all, ra_all, vol_all = [], [], []
    for d in keys:
        o, h, l, c, v = B[d]
        rv = realized_vol(c, p.rv_n); ra = np.abs(np.r_[c[0] / o[0] - 1, np.diff(c) / c[:-1]])
        if len(rv_all) >= 20:
            rvh = np.array(rv_all[-hist_n:]); rah = np.nanmedian(np.array(ra_all[-hist_n:]), axis=0)
            vref = np.nanmean(np.array(vol_all[-20:]), axis=0); relv = v / np.where(vref > 0, vref, np.nan)
            vc = vwap_context(h, l, c, v)
            reg = classify(c, adxv[d], ema20[d], ema50[d], vc["vwap"], vc["slope"], rv, ra, relv, rvh, rah, p)
            out[d] = {"bars": B[d], "vwap": vc, "regime": reg, "relvol": relv, "adx": adxv[d],
                      "ema20": ema20[d], "ema50": ema50[d]}
        rv_all.append(rv); ra_all.append(ra); vol_all.append(v)
    return out
