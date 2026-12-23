"""Batería de estrategias clásicas de indicadores en NQ (petición del usuario: «testea cada estrategia»).
Fijado ANTES de mirar, un solo juego de parámetros de manual por estrategia, sin optimizar:
INTRADÍA (velas de 5 min de la sesión 9:30-16:00 ET, indicadores continuos entre sesiones como en TradingView con RTH):
  entradas al cierre de vela entre 9:35 y 15:30, una posición, stop 50 pts intravela, cierre obligatorio al final de la sesión.
  1 MNQ, coste 1,75 pts por operación (2 ticks/lado + comisión).
DIARIO (cierres de sesión, se mantiene la posición de un día a otro, sin stop): solo para capital propio.
Regla: dev (2018-21) > 0 y val (2022-24) > 0 con n_val >= 30 → luego se mira prueba (2025-26) y forward."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
from data.loaders import sessions, daily_from_sessions
from run_ruido_mejoras import dd, racha
COSTE, PV, STOP = 1.75, 2.0, 50.0
PARTS = [("dev", "2018-01-01", "2021-12-31"), ("val", "2022-01-01", "2024-12-31"), ("test", "2025-01-01", "2026-10-02"), ("fwd", "2026-10-03", "2026-12-31")]

S = [s for s in sessions() if s.date.year >= 2018 and s.close_min == 390]
rows = []
for di, s in enumerate(S):
    for k in range(78):
        x = s.m[5 * k:5 * k + 5]; ok = ~np.isnan(x[:, 0])
        if ok.any():
            y = x[ok]; rows.append((di, k, y[0, 0], y[:, 1].max(), y[:, 2].min(), y[-1, 3], np.nansum(y[:, 4])))
B = pd.DataFrame(rows, columns=["d", "k", "o", "h", "l", "c", "v"])
O, H, L, C, V, D, K = (B[c].to_numpy() for c in ("o", "h", "l", "c", "v", "d", "k"))
fechas = np.array([s.date for s in S])
n = len(C)
ema = lambda x, p: pd.Series(x).ewm(span=p, adjust=False).mean().to_numpy()
rma = lambda x, p: pd.Series(x).ewm(alpha=1 / p, adjust=False).mean().to_numpy()
pc = np.r_[C[0], C[:-1]]
TR = np.maximum(H - L, np.maximum(abs(H - pc), abs(L - pc)))
cs = pd.Series(C)
# indicadores
tp = (H + L + C) / 3
g = pd.Series(D)
cv = pd.Series(tp * V).groupby(g).cumsum().to_numpy(); vv = pd.Series(V).groupby(g).cumsum().to_numpy()
VWAP = cv / np.maximum(vv, 1)
v2 = pd.Series(tp * tp * V).groupby(g).cumsum().to_numpy() / np.maximum(vv, 1)
VSD = np.sqrt(np.maximum(v2 - VWAP ** 2, 0))
mid = cs.rolling(20).mean().to_numpy(); sd = cs.rolling(20).std(ddof=0).to_numpy()
E20 = ema(C, 20); ATR10 = rma(TR, 10); ATR14 = rma(TR, 14)
HH20 = pd.Series(H).rolling(20).max().shift(1).to_numpy(); LL20 = pd.Series(L).rolling(20).min().shift(1).to_numpy()
HH10 = pd.Series(H).rolling(10).max().shift(1).to_numpy(); LL10 = pd.Series(L).rolling(10).min().shift(1).to_numpy()
macd = ema(C, 12) - ema(C, 26); sig = ema(macd, 9)
dlt = np.diff(C, prepend=C[0]); RSI = 100 - 100 / (1 + rma(np.maximum(dlt, 0), 14) / np.maximum(rma(np.maximum(-dlt, 0), 14), 1e-9))
LL14 = pd.Series(L).rolling(14).min().to_numpy(); HH14 = pd.Series(H).rolling(14).max().to_numpy()
STK = pd.Series(100 * (C - LL14) / np.maximum(HH14 - LL14, 1e-9)).rolling(3).mean().to_numpy()
up = H - np.r_[H[0], H[:-1]]; dn = np.r_[L[0], L[:-1]] - L
pdm = np.where((up > dn) & (up > 0), up, 0); mdm = np.where((dn > up) & (dn > 0), dn, 0)
PDI = 100 * rma(pdm, 14) / np.maximum(ATR14, 1e-9); MDI = 100 * rma(mdm, 14) / np.maximum(ATR14, 1e-9)
ADX = rma(100 * abs(PDI - MDI) / np.maximum(PDI + MDI, 1e-9), 14)
E9, E21 = ema(C, 9), ema(C, 21)
# supertrend 10,3
hl2 = (H + L) / 2; ub0 = hl2 + 3 * ATR10; lb0 = hl2 - 3 * ATR10
ST = np.zeros(n, int); fub = ub0.copy(); flb = lb0.copy(); ST[0] = 1
for i in range(1, n):
    fub[i] = ub0[i] if (ub0[i] < fub[i - 1] or C[i - 1] > fub[i - 1]) else fub[i - 1]
    flb[i] = lb0[i] if (lb0[i] > flb[i - 1] or C[i - 1] < flb[i - 1]) else flb[i - 1]
    ST[i] = 1 if C[i] > fub[i - 1] else -1 if C[i] < flb[i - 1] else ST[i - 1]

def estado(nombre, i, pos):
    """posición deseada tras el cierre de la vela i"""
    c = C[i]
    if nombre == "VWAP tendencia (lado del VWAP)": return 1 if c > VWAP[i] else -1
    if nombre == "VWAP reversión (±2σ → VWAP)":
        if pos == 1 and c >= VWAP[i] or pos == -1 and c <= VWAP[i]: return 0
        return 1 if c < VWAP[i] - 2 * VSD[i] else -1 if c > VWAP[i] + 2 * VSD[i] else pos
    if nombre == "Bollinger reversión (20,2)":
        if pos == 1 and c >= mid[i] or pos == -1 and c <= mid[i]: return 0
        return 1 if c < mid[i] - 2 * sd[i] else -1 if c > mid[i] + 2 * sd[i] else pos
    if nombre == "Bollinger ruptura (20,2)":
        if pos == 1 and c < mid[i] or pos == -1 and c > mid[i]: pos = 0
        return 1 if c > mid[i] + 2 * sd[i] else -1 if c < mid[i] - 2 * sd[i] else pos
    if nombre == "Keltner ruptura (EMA20 ± 2 ATR)":
        if pos == 1 and c < E20[i] or pos == -1 and c > E20[i]: pos = 0
        return 1 if c > E20[i] + 2 * ATR10[i] else -1 if c < E20[i] - 2 * ATR10[i] else pos
    if nombre == "Donchian 20/10":
        if pos == 1 and c < LL10[i] or pos == -1 and c > HH10[i]: pos = 0
        return 1 if c > HH20[i] else -1 if c < LL20[i] else pos
    if nombre == "Supertrend (10,3)": return ST[i]
    if nombre == "MACD (12,26,9) cruce": return 1 if macd[i] > sig[i] else -1
    if nombre == "Cruce EMA 9/21": return 1 if E9[i] > E21[i] else -1
    if nombre == "RSI 14 reversión (30/70 → 50)":
        if pos == 1 and RSI[i] > 50 or pos == -1 and RSI[i] < 50: return 0
        return 1 if RSI[i] < 30 else -1 if RSI[i] > 70 else pos
    if nombre == "Estocástico (14,3) reversión (20/80 → 50)":
        if pos == 1 and STK[i] > 50 or pos == -1 and STK[i] < 50: return 0
        return 1 if STK[i] < 20 else -1 if STK[i] > 80 else pos
    if nombre == "ADX > 25 con DI":
        if ADX[i] < 20: return 0
        if ADX[i] > 25: return 1 if PDI[i] > MDI[i] else -1
        return pos

def intradia(nombre):
    res = []; pos = 0; ent = 0.0
    for i in range(n):
        k = K[i]
        if pos and ((L[i] <= ent - STOP) if pos == 1 else (H[i] >= ent + STOP)):
            res.append((D[i], -STOP - COSTE)); pos = 0
        if i + 1 < n and D[i + 1] == D[i] and k < 77:
            want = estado(nombre, i, pos) if k <= 71 else (pos if estado(nombre, i, pos) == pos else 0)
            if np.isnan(want) if isinstance(want, float) else False: want = pos
            if want != pos:
                if pos: res.append((D[i], pos * (C[i] - ent) - COSTE))
                pos = int(want); ent = C[i]
        else:
            if pos: res.append((D[i], pos * (C[i] - ent) - COSTE)); pos = 0
    return res

def dia_simple(nombre):
    """estrategias de un movimiento por día"""
    res = []
    first = {}; last = {}
    for i in range(n):
        first.setdefault(D[i], i); last[D[i]] = i
    for d in range(1, len(S)):
        if d not in first or d - 1 not in last: continue
        a, z = first[d], last[d]; prev = C[last[d - 1]]; op = O[a]
        if nombre.startswith("Gap"):
            gap = op / prev - 1
            if abs(gap) < 0.0025: continue
            lado = -np.sign(gap) if "relleno" in nombre else np.sign(gap)
            tgt = prev if "relleno" in nombre else None
            out = None
            for i in range(a, z + 1):
                if (L[i] <= op - STOP) if lado == 1 else (H[i] >= op + STOP): out = -STOP; break
                if tgt is not None and ((H[i] >= tgt) if lado == 1 else (L[i] <= tgt)): out = abs(tgt - op); break
            if out is None: out = lado * (C[z] - op)
            res.append((d, out - COSTE))
        if nombre.startswith("Momentum intradía"):
            i10 = a + 5; i1530 = a + 71
            if i1530 > z: continue
            lado = np.sign(C[i10] / prev - 1)
            if lado: res.append((d, lado * (C[z] - C[i1530]) - COSTE))
        if nombre.startswith("Impulso de apertura"):
            i = a + 5
            lado = np.sign(C[i] - op); ent = C[i]; out = None
            for j in range(i + 1, z + 1):
                if (L[j] <= ent - STOP) if lado == 1 else (H[j] >= ent + STOP): out = -STOP; break
            if out is None: out = lado * (C[z] - ent)
            if lado: res.append((d, out - COSTE))
    return res

def diario(nombre, Dly):
    c = Dly.close.to_numpy(); o = Dly.open.to_numpy(); h = Dly.high.to_numpy(); l = Dly.low.to_numpy()
    s_ = pd.Series(c); res = []; pos = 0; ent = 0
    m20 = s_.rolling(20).mean().to_numpy(); sd20 = s_.rolling(20).std(ddof=0).to_numpy()
    hh55 = pd.Series(h).rolling(55).max().shift(1).to_numpy(); ll55 = pd.Series(l).rolling(55).min().shift(1).to_numpy()
    hh20 = pd.Series(h).rolling(20).max().shift(1).to_numpy(); ll20 = pd.Series(l).rolling(20).min().shift(1).to_numpy()
    s50 = s_.rolling(50).mean().to_numpy(); s200 = s_.rolling(200).mean().to_numpy()
    md = ema(c, 12) - ema(c, 26); sg = ema(md, 9)
    if nombre == "Overnight (largo del cierre a la apertura)":
        return [(Dly.index[i], o[i] - c[i - 1] - COSTE) for i in range(1, len(c))]
    if nombre == "Intradía (largo de la apertura al cierre)":
        return [(Dly.index[i], c[i] - o[i] - COSTE) for i in range(len(c))]
    for i in range(200, len(c)):
        if nombre == "Tortugas 55/20 (diario)":
            want = pos
            if pos == 1 and c[i] < ll20[i] or pos == -1 and c[i] > hh20[i]: want = 0
            if c[i] > hh55[i]: want = 1
            elif c[i] < ll55[i]: want = -1
        elif nombre == "Media 50/200 (diario, solo largos)": want = 1 if s50[i] > s200[i] else 0
        elif nombre == "Bollinger reversión (diario, solo largos)":
            want = 0 if pos == 1 and c[i] >= m20[i] else 1 if c[i] < m20[i] - 2 * sd20[i] else pos
        elif nombre == "MACD (diario)": want = 1 if md[i] > sg[i] else -1
        if want != pos:
            if pos: res.append((Dly.index[i], pos * (c[i] - ent) - COSTE))
            pos = want; ent = c[i]
    return res

def informe(nombre, res, idx_to_date):
    d = pd.DataFrame(res, columns=["d", "pts"]); d["date"] = [idx_to_date(x) for x in d.d]; d["usd"] = d.pts * PV
    per = {p: d[(d.date >= a) & (d.date <= b)].usd for p, a, b in PARTS}
    x = d.usd.to_numpy(); pasa = per["dev"].mean() > 0 and per["val"].mean() > 0 and len(per["val"]) >= 30
    pf = x[x > 0].sum() / max(-x[x <= 0].sum(), 1e-9)
    print(f"{'✅' if pasa else '❌'} {nombre:45s} | " + " · ".join(f"{p} {v.mean():+6.1f}$ ({len(v)})" for p, v in per.items()) +
          f" | PF {pf:.2f} total {x.sum():+.0f}$ DD {dd(x):.0f} acierto {100*(x>0).mean():.0f}%", flush=True)

f_d = lambda d: pd.Timestamp(fechas[d])
for nm in ["VWAP tendencia (lado del VWAP)", "VWAP reversión (±2σ → VWAP)", "Bollinger reversión (20,2)", "Bollinger ruptura (20,2)",
           "Keltner ruptura (EMA20 ± 2 ATR)", "Donchian 20/10", "Supertrend (10,3)", "MACD (12,26,9) cruce", "Cruce EMA 9/21",
           "RSI 14 reversión (30/70 → 50)", "Estocástico (14,3) reversión (20/80 → 50)", "ADX > 25 con DI"]:
    informe("5m · " + nm, intradia(nm), f_d)
for nm in ["Gap relleno (gap > 0,25 %, objetivo cierre de ayer)", "Gap a favor (gap > 0,25 %)", "Momentum intradía (Gao et al.: 9:30→10:00 decide 15:30-16:00)",
           "Impulso de apertura (dirección 9:30-10:00 hasta el cierre)"]:
    informe("día · " + nm, dia_simple(nm), f_d)
Dly = daily_from_sessions(sessions()); Dly = Dly[Dly.index >= "2017-01-01"]
for nm in ["Overnight (largo del cierre a la apertura)", "Intradía (largo de la apertura al cierre)", "Tortugas 55/20 (diario)",
           "Media 50/200 (diario, solo largos)", "Bollinger reversión (diario, solo largos)", "MACD (diario)"]:
    r = [x for x in diario(nm, Dly) if pd.Timestamp(x[0]) >= pd.Timestamp("2018-01-01")]
    informe("diario · " + nm, r, lambda t: pd.Timestamp(t))
