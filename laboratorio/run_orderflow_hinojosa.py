"""Setup "order flow" de Luis Hinojosa (clases del reto de 14 días), mecanizado. Reglas fijadas ANTES de ver resultados.

Velas de 15 min, 24 h (datos Databento 1 min → 15 min, hora de NY). Para VENTAS (compras = espejo):
1. Inducement (liquidez) = máximo de un pullback COMPLETO dentro de un impulso bajista: tras el último mínimo, una vela
   supera el máximo de la vela que hizo ese mínimo (empieza el retroceso) y después otra vela rompe el mínimo de la vela
   que marcó el último mínimo (sigue el impulso). El máximo del retroceso queda como inducement.
   Si el retroceso supera el máximo donde empezó el impulso bajista, la estructura bajista se anula y se reinicia.
2. Toma de liquidez: una vela supera un inducement todavía no tomado.
3. Order flow = las ÚLTIMAS velas alcistas CONSECUTIVAS de la subida que marca el máximo desde la toma (si la vela del
   máximo es bajista se incluye su mecha). Zona = [mínimo de la primera de esas velas, máximo]. Si el precio sigue
   subiendo, la zona se actualiza con la última inyección de compras.
4. Confirmación: cualquier vela CIERRA por debajo del mínimo de la zona.
5. Entrada: venta límite en el mínimo de la zona (retesteo). Stop = máximo de la zona + margen fijo. Objetivo 2R.
   La orden se cancela si el precio toca el stop antes de llenarse o tras 32 velas (8 h). Una operación a la vez.
6. Sin órdenes nuevas ni llenados de 16:00 a 18:00 NY (spreads del cierre). La toma de liquidez caduca a las 96 velas.
Variantes: sin filtro / filtro de tendencia H4 (solo a favor de la EMA 50 de velas de 4 h, cerradas).
Márgenes del stop: NQ 3 pts, ES 1 pt, oro 1 $. Costes base del laboratorio: límite sin deslizamiento; stop con 2 ticks;
0,75 $ por lado y contrato (MNQ / MES / MGC).
Regla de paso: dev (2018-21) > 0 y val (2022-24) > 0 con n_val >= 30. Prueba 2025-26 y forward oct-dic 2026 aparte.
Lo que él afirma: 60-65 % de acierto a 2:1 (el empate a 2:1 está en 33 %).
"""
import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
OUT = ROOT / "experiments" / (datetime.now().strftime("%Y%m%d_%H%M%S") + "_orderflow_hinojosa")
C = ROOT.parent / "alpaca" / ".lab_cache"
INSTR = {
    "NQ": dict(files=["databento_nq_1m_2018_2024.pkl", "databento_glbx_1m.pkl"], sym="NQ.c.0", pv=2.0, tick=0.25, margen=3.0),
    "ES": dict(files=["databento_es_1m_2018_2026.pkl"], sym="ES.c.0", pv=5.0, tick=0.25, margen=1.0),
    "ORO": dict(files=["databento_gc_1m_2018_2026.pkl"], sym="GC.v.0", pv=10.0, tick=0.1, margen=1.0),
}
PARTS = [("dev", "2018-01-01", "2021-12-31"), ("val", "2022-01-01", "2024-12-31"),
         ("test", "2025-01-01", "2026-10-02"), ("fwd", "2026-10-03", "2026-12-31")]
FIJO = 0.75


def barras(name):
    cfg = INSTR[name]
    df = pd.concat([pd.read_pickle(C / f) for f in cfg["files"]])
    df = df[df["symbol"] == cfg["sym"]].sort_index()
    df = df[~df.index.duplicated()]
    df.index = df.index.tz_convert("America/New_York")
    b = df.resample("15min").agg({"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()
    h4 = df["close"].resample("4h").last().dropna()
    ema = h4.ewm(span=50, adjust=False).mean()
    ema = ema.shift(1)                                     # solo velas de 4 h ya cerradas
    b["ema4h"] = ema.reindex(b.index, method="ffill")
    b["c4h"] = h4.shift(1).reindex(b.index, method="ffill")
    return b


def senales(b, lado):
    """Devuelve lista de (i_confirmación, entrada, stop) para un lado (-1 ventas, +1 compras).
    Para compras se espeja el precio y se reutiliza la lógica de ventas."""
    O, H, L, Cl = b.open.to_numpy(), b.high.to_numpy(), b.low.to_numpy(), b.close.to_numpy()
    if lado == 1:
        O, H, L, Cl = -O, -L, -H, -Cl
    n = len(O)
    out = []
    imp_top = H[0]; last_low = 0; pb = False; ph = -np.inf
    induc = []                                              # máximos de pullback aún no tomados
    grab = None                                             # dict con el estado tras una toma de liquidez
    for i in range(1, n):
        # 2) toma de liquidez de algún inducement vivo
        tomados = [x for x in induc if H[i] > x]
        if tomados:
            induc = [x for x in induc if H[i] <= x]
            if grab is None:
                grab = dict(i0=i, maxh=-np.inf)
        # 3) order flow: última inyección alcista que marca el máximo desde la toma
        if grab is not None:
            if H[i] >= grab["maxh"]:
                grab["maxh"] = H[i]
                j = i if Cl[i] > O[i] else i - 1
                k = j
                while k - 1 >= 0 and Cl[k - 1] > O[k - 1]:
                    k -= 1
                if j >= 0 and Cl[j] > O[j] and j >= k:
                    grab["zlow"] = L[k]
                elif Cl[i] > O[i]:
                    grab["zlow"] = L[i]
                grab["ztop"] = grab["maxh"]
            elif "zlow" in grab and Cl[i] < grab["zlow"]:
                out.append((i, grab["zlow"], grab["ztop"]))   # 4) confirmación
                grab = None
            elif i - grab["i0"] > 96:
                grab = None
        # 1) estructura bajista e inducements
        if L[i] < L[last_low]:
            if pb and ph > -np.inf:
                induc.append(ph)
            pb, ph, last_low = False, -np.inf, i
        else:
            if H[i] > H[last_low]:
                pb = True
            if pb:
                ph = max(ph, H[i])
                if ph > imp_top:                           # se rompe el inicio del impulso: estructura anulada
                    imp_top, last_low, pb, ph, induc = ph, i, False, -np.inf, []
    if lado == 1:
        out = [(i, -e, -s) for i, e, s in out]
    return out


def simular(b, name, filtro):
    cfg = INSTR[name]
    pv, tick, margen = cfg["pv"], cfg["tick"], cfg["margen"]
    H, L, Cl = b.high.to_numpy(), b.low.to_numpy(), b.close.to_numpy()
    hh = b.index.hour.to_numpy() * 60 + b.index.minute.to_numpy()
    cerrado = (hh >= 16 * 60) & (hh < 18 * 60)
    sig = [(i, -1, e, s + margen) for i, e, s in senales(b, -1)] + [(i, 1, e, s - margen) for i, e, s in senales(b, 1)]
    sig.sort()
    trades, libre_desde = [], 0
    ema, c4 = b.ema4h.to_numpy(), b.c4h.to_numpy()
    for i, lado, e, st in sig:
        if i < libre_desde or cerrado[i]:
            continue
        if filtro and not (np.isfinite(ema[i]) and (c4[i] > ema[i]) == (lado == 1)):
            continue
        r = abs(e - st)
        if r <= 0:
            continue
        tp = e + lado * 2 * r
        # orden límite desde la vela siguiente
        fill = None
        for j in range(i + 1, min(i + 33, len(H))):
            toca_stop = (H[j] >= st) if lado == -1 else (L[j] <= st)
            toca_ent = (H[j] >= e) if lado == -1 else (L[j] <= e)
            if cerrado[j]:
                continue
            if toca_ent:
                fill = j
                break
            if toca_stop:
                break
        if fill is None:
            continue
        res, k = None, fill
        while k < len(H):
            sl_hit = (H[k] >= st) if lado == -1 else (L[k] <= st)
            tp_hit = ((L[k] <= tp) if lado == -1 else (H[k] >= tp)) and k > fill
            if sl_hit:
                res = -(r + 2 * tick) ; break
            if tp_hit:
                res = 2 * r; break
            k += 1
        if res is None:
            break
        usd = res * pv - 2 * FIJO
        trades.append(dict(date=b.index[fill].tz_localize(None), lado=lado, r_pts=r, usd=usd, R=usd / (r * pv),
                           gana=res > 0, hora_it=b.index[fill].tz_convert("Europe/Rome").hour,
                           dias=(b.index[k] - b.index[fill]).total_seconds() / 86400))
        libre_desde = k + 1
    return pd.DataFrame(trades)


def resumen(d):
    r = {}
    for name, a, b_ in PARTS:
        x = d[(d.date >= a) & (d.date <= b_)]
        if len(x) == 0:
            r[name] = dict(n=0); continue
        g, p = x.usd[x.usd > 0].sum(), -x.usd[x.usd <= 0].sum()
        r[name] = dict(n=len(x), acierto=round(100 * x.gana.mean(), 1), R_op=round(x.R.mean(), 3),
                       usd_op=round(x.usd.mean(), 2), total=round(x.usd.sum()), pf=round(g / p, 2) if p else None)
    r["pasa"] = bool(r["dev"].get("usd_op", -1) > 0 and r["val"].get("usd_op", -1) > 0 and r["val"].get("n", 0) >= 30)
    r["stop_mediano_pts"] = round(float(d.r_pts.median()), 2)
    r["horas_ventana_14_1730_it"] = dict(n=int(((d.hora_it >= 14) & (d.hora_it < 18)).sum()),
                                         acierto=round(100 * d[(d.hora_it >= 14) & (d.hora_it < 18)].gana.mean(), 1))
    return r


def main():
    OUT.mkdir(parents=True)
    res = {}
    for name in INSTR:
        b = barras(name)
        for filtro in (False, True):
            key = f"{name} | {'filtro EMA50 H4' if filtro else 'sin filtro'}"
            d = simular(b, name, filtro)
            res[key] = resumen(d)
            d.to_csv(OUT / f"{name}_{'filtro' if filtro else 'sin'}.csv", index=False)
            print(key, json.dumps(res[key], ensure_ascii=False, default=float), flush=True)
    (OUT / "resultados.json").write_text(json.dumps(res, indent=1, ensure_ascii=False, default=float))
    print(OUT)


if __name__ == "__main__":
    main()
