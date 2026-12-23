"""Zona de ruido 50/100 (lógica del indicador) + UN FILTRO (petición del usuario). Fijado antes de mirar:
F1 Volatilidad: operar solo si el ruido de cierre de 14 días está por encima de su mediana del último año
   (hipótesis anotada en octubre en el diario: «solo en régimen de volatilidad media/alta»).
F2 Tendencia diaria: solo largos si el cierre de ayer > media de 50 sesiones; solo cortos si está por debajo.
F3 Confirmación: entrar solo si DOS cierres de media hora seguidos quedan fuera de la banda (el 2.º es la entrada).
Selección: debe ganar en dev y val y mejorar (total dev+val / |DD dev+val|) frente a la base; la elegida se mide una vez en
prueba y forward. 1 MNQ, 1,75 pts de coste."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
from data.loaders import sessions, bars5
from run_ruido_mejoras import dd, racha
COSTE = 1.75
PARTS = [("dev", "2018-01-01", "2021-12-31"), ("val", "2022-01-01", "2024-12-31"), ("test", "2025-01-01", "2026-10-02"), ("fwd", "2026-10-03", "2026-12-31")]

def dia(b, sigma, pc, f, ctx):
    o = b[0, 0]; ub, lb = max(o, pc) * (1 + sigma), min(o, pc) * (1 - sigma)
    tw = np.cumsum((b[:, 1] + b[:, 2] + b[:, 3]) / 3) / np.arange(1, 79)
    pos, ent, res, prevOut = 0, 0.0, [], 0
    if f == "F1" and not ctx["vol_alta"]: return res
    for k in range(78):
        if pos:
            sl, tp = ent - pos * 50, ent + pos * 100
            if (b[k, 2] <= sl) if pos == 1 else (b[k, 1] >= sl): res.append(-50 - COSTE); pos = 0
            elif (b[k, 1] >= tp) if pos == 1 else (b[k, 2] <= tp): res.append(100 - COSTE); pos = 0
        end = 570 + 5 * (k + 1)
        if 600 <= end <= 930 and (end - 570) % 30 == 0:
            cl = b[k, 3]
            if (pos == 1 and cl < max(ub[k], tw[k])) or (pos == -1 and cl > min(lb[k], tw[k])):
                res.append(pos * (cl - ent) - COSTE); pos = 0
            out = 1 if cl > ub[k] else -1 if cl < lb[k] else 0
            ok = out != 0
            if f == "F2": ok = ok and ((out == 1) == ctx["alcista"])
            if f == "F3": ok = ok and out == prevOut
            if pos == 0 and ok: pos = out; ent = cl
            prevOut = out
        if end == 955 and pos: res.append(pos * (b[k, 3] - ent) - COSTE); pos = 0
    return res

def correr(f):
    rows, hist, pc, closes, ruidoCierre = [], [], None, [], []
    for s in [s for s in sessions() if s.date.year >= 2018]:
        b = bars5(s); full = len(b) == 78 and not np.isnan(b[:, 3]).any()
        if full and len(hist) >= 14 and pc is not None and len(closes) >= 50:
            sig = np.mean(hist[-14:], axis=0)
            ref = ruidoCierre[-250:]
            ctx = dict(vol_alta=sig[-1] > np.median(ref) if len(ref) >= 60 else True, alcista=closes[-1] > np.mean(closes[-50:]))
            rows += [(s.date, r * 2.0) for r in dia(b, sig, pc, f, ctx)]
        if full:
            hist.append(np.abs(b[:, 3] / b[0, 0] - 1))
            if len(hist) >= 14: ruidoCierre.append(np.mean(hist[-14:], axis=0)[-1])
        last = b[~np.isnan(b[:, 3])]
        if len(last): pc = last[-1, 3]; closes.append(pc)
    return pd.DataFrame(rows, columns=["date", "net"])

out = {}
for f in (() if len(sys.argv) > 1 else ("base", "F1", "F2", "F3")):
    d = correr(f); x = d.net.to_numpy(); dv = d[d.date <= "2024-12-31"].net.to_numpy()
    per = {p: d[(d.date >= a) & (d.date <= b_)].net for p, a, b_ in PARTS}
    sc = dv.sum() / abs(dd(dv))
    out[f] = sc
    print(f"{f:4s} | " + " ".join(f"{p} {v.mean():+.2f}$ ({len(v)})" for p, v in per.items()),
          f"| score dev+val {sc:.1f} | total {x.sum():.0f} DD {dd(x):.0f} racha {racha(x)} | acierto {100*(x>0).mean():.0f}% | años+ {(d.groupby(d.date.dt.year).net.sum()>0).sum()}/9", flush=True)

# ── 2.ª ronda (petición del usuario: «como el horario o una EMA»), fijada antes de mirar:
# F4 EMA 200 diaria (cierres de sesión): solo largos si el cierre de ayer > EMA200; solo cortos si está por debajo.
# F5 EMA 50 de velas de 4 h (24 h, solo velas ya cerradas en el momento de la decisión): a favor de la EMA.
if len(sys.argv) > 1 and sys.argv[1] == "ema":
    from data.loaders import nq_1m
    c4 = nq_1m()["close"].resample("4h").last().dropna()
    ema4 = c4.ewm(span=50, adjust=False).mean()
    cierre4 = pd.Series(ema4.values, index=c4.index + pd.Timedelta(hours=4))    # disponible al cerrar la vela
    precio4 = pd.Series(c4.values, index=c4.index + pd.Timedelta(hours=4))
    def dia2(b, sigma, pc, f, ctx, fecha):
        o = b[0, 0]; ub, lb = max(o, pc) * (1 + sigma), min(o, pc) * (1 - sigma)
        tw = np.cumsum((b[:, 1] + b[:, 2] + b[:, 3]) / 3) / np.arange(1, 79)
        pos, ent, res = 0, 0.0, []
        for k in range(78):
            if pos:
                sl, tp = ent - pos * 50, ent + pos * 100
                if (b[k, 2] <= sl) if pos == 1 else (b[k, 1] >= sl): res.append(-50 - COSTE); pos = 0
                elif (b[k, 1] >= tp) if pos == 1 else (b[k, 2] <= tp): res.append(100 - COSTE); pos = 0
            end = 570 + 5 * (k + 1)
            if 600 <= end <= 930 and (end - 570) % 30 == 0:
                cl = b[k, 3]
                if (pos == 1 and cl < max(ub[k], tw[k])) or (pos == -1 and cl > min(lb[k], tw[k])):
                    res.append(pos * (cl - ent) - COSTE); pos = 0
                out = 1 if cl > ub[k] else -1 if cl < lb[k] else 0
                if f == "F4": alc = ctx["sobre_ema200"]
                else:
                    t = (pd.Timestamp(fecha).tz_localize("America/New_York") + pd.Timedelta(minutes=end))
                    j = cierre4.index.searchsorted(t, side="right") - 1
                    alc = precio4.iloc[j] > cierre4.iloc[j]
                if pos == 0 and out != 0 and ((out == 1) == alc): pos = out; ent = cl
            if end == 955 and pos: res.append(pos * (b[k, 3] - ent) - COSTE); pos = 0
        return res
    for f in ("F4", "F5"):
        rows, hist, pc, closes = [], [], None, []
        for s in [s for s in sessions() if s.date.year >= 2018]:
            b = bars5(s); full = len(b) == 78 and not np.isnan(b[:, 3]).any()
            if full and len(hist) >= 14 and pc is not None and len(closes) >= 200:
                e200 = pd.Series(closes).ewm(span=200, adjust=False).mean().iloc[-1]
                rows += [(s.date, r * 2.0) for r in dia2(b, np.mean(hist[-14:], axis=0), pc, f, dict(sobre_ema200=closes[-1] > e200), s.date)]
            if full: hist.append(np.abs(b[:, 3] / b[0, 0] - 1))
            last = b[~np.isnan(b[:, 3])]
            if len(last): pc = last[-1, 3]; closes.append(pc)
        d = pd.DataFrame(rows, columns=["date", "net"]); x = d.net.to_numpy(); dv = d[d.date <= "2024-12-31"].net.to_numpy()
        per = {p: d[(d.date >= a) & (d.date <= b_)].net for p, a, b_ in PARTS}
        print(f"{f:4s} | " + " ".join(f"{p} {v.mean():+.2f}$ ({len(v)})" for p, v in per.items()),
              f"| score dev+val {dv.sum()/abs(dd(dv)):.1f} | total {x.sum():.0f} DD {dd(x):.0f} racha {racha(x)} | años+ {(d.groupby(d.date.dt.year).net.sum()>0).sum()}/9", flush=True)
