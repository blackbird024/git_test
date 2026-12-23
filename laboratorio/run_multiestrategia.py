"""Multiestrategia para CAPITAL PROPIO (petición del usuario): combina las únicas tres ideas que han pasado el protocolo.
Fijado antes de mirar la combinación: 1 MNQ en cada una, P&L diario a precio de cierre, sin optimizar pesos.
  A Zona de ruido 50/100 con salida por banda (la validada), intradía.
  B RSI(2) < 10 con cierre > media 200 → compra al cierre, vende al cierre > media 5 (Connors; S5a de run_sistemas_simples).
  C Overnight: largo del cierre de la sesión (16:00 ET) a la apertura del día siguiente (9:30 ET); días de vencimiento fuera.
Se mide cada una y la cartera A+B+C por periodos (dev 2018-21, val 2022-24, prueba 2025-26), correlaciones,
Sharpe anual, peor caída, peor mes y % de meses positivos."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
from data.loaders import sessions, bars5, daily_from_sessions
import run_sistemas_simples as SS

# A: zona de ruido (mismo motor que el indicador)
COSTE = 1.75
def dia(b, sigma, pc):
    o = b[0, 0]; ub, lb = max(o, pc) * (1 + sigma), min(o, pc) * (1 - sigma)
    tw = np.cumsum((b[:, 1] + b[:, 2] + b[:, 3]) / 3) / np.arange(1, 79); pos, ent, r = 0, 0.0, 0.0
    for k in range(78):
        if pos:
            if (b[k, 2] <= ent - 50) if pos == 1 else (b[k, 1] >= ent + 50): r += -50 - COSTE; pos = 0
            elif (b[k, 1] >= ent + 100) if pos == 1 else (b[k, 2] <= ent - 100): r += 100 - COSTE; pos = 0
        end = 570 + 5 * (k + 1)
        if 600 <= end <= 930 and (end - 570) % 30 == 0:
            cl = b[k, 3]
            if (pos == 1 and cl < max(ub[k], tw[k])) or (pos == -1 and cl > min(lb[k], tw[k])): r += pos * (cl - ent) - COSTE; pos = 0
            if pos == 0 and (cl > ub[k] or cl < lb[k]): pos = 1 if cl > ub[k] else -1; ent = cl
        if end == 955 and pos: r += pos * (b[k, 3] - ent) - COSTE; pos = 0
    return r
S = [s for s in sessions() if s.date.year >= 2018]
A = {}; hist = []; pc = None
for s in S:
    b = bars5(s); full = len(b) == 78 and not np.isnan(b[:, 3]).any()
    A[pd.Timestamp(s.date)] = dia(b, np.mean(hist[-14:], axis=0), pc) * 2 if (full and len(hist) >= 14 and pc is not None) else 0.0
    if full: hist.append(np.abs(b[:, 3] / b[0, 0] - 1))
    last = b[~np.isnan(b[:, 3])]; pc = last[-1, 3] if len(last) else pc
A = pd.Series(A)

# B: RSI2 diario, P&L diario mientras está dentro
d = SS.diario(); C_, s200, s5, rsi, dp = d["a"].to_numpy(), d["sma200"].to_numpy(), d["sma5"].to_numpy(), d["rsi2"].to_numpy(), d["dp"].to_numpy()
B = np.zeros(len(d)); pos = False; coste = SS.mnq("base").round_trip_usd()
for i in range(len(d)):
    if pos:
        B[i] += dp[i] * 2
        if C_[i] > s5[i]: pos = False; B[i] -= coste
    elif rsi[i] < 10 and C_[i] > s200[i]: pos = True
B = pd.Series(B, index=pd.DatetimeIndex(d.index).normalize())

# C: overnight
D = daily_from_sessions(sessions())
on = (D.open - D.close.shift(1)) * 2 - COSTE * 2
inst_change = pd.Series([s.instrument_id for s in sessions()], index=D.index)
on[inst_change != inst_change.shift(1)] = 0.0
C = pd.Series(on.values, index=pd.DatetimeIndex(D.index)).fillna(0)

P = pd.concat({"A zona de ruido": A, "B RSI2 diario": B, "C overnight": C}, axis=1).fillna(0)
P = P[(P.index >= "2018-02-01") & (P.index <= "2026-12-22")]
P["Cartera A+B+C"] = P.sum(axis=1)
P["Cartera A+B"] = P["A zona de ruido"] + P["B RSI2 diario"]
PER = [("2018-21", "2018-01-01", "2021-12-31"), ("2022-24", "2022-01-01", "2024-12-31"), ("2025-26", "2025-01-01", "2026-12-31")]
def m(x):
    eq = x.cumsum(); ddv = (eq - eq.cummax()).min(); mm = x.groupby(x.index.to_period("M")).sum()
    sh = x.mean() / x.std() * np.sqrt(252) if x.std() > 0 else 0
    return x.sum(), sh, ddv, mm.min(), 100 * (mm > 0).mean()
print("Correlación diaria:\n", P[["A zona de ruido", "B RSI2 diario", "C overnight"]].corr().round(2).to_string())
for col in P.columns:
    t, sh, ddv, wm, pm = m(P[col])
    per = " · ".join(f"{n} {P[col][(P.index >= a) & (P.index <= b)].sum():+.0f}$" for n, a, b in PER)
    yrs = (P[col].groupby(P.index.year).sum() > 0).sum()
    print(f"{col:18s} | total {t:+.0f}$ | {per} | Sharpe {sh:.2f} | peor caída {ddv:.0f}$ | peor mes {wm:.0f}$ | meses+ {pm:.0f}% | años+ {yrs}/9", flush=True)
