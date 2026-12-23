"""Setup «order flow» de Hinojosa (run_orderflow_hinojosa.py, mismas reglas) + FILTRO DE ESTRUCTURA = lógica de
«Smart Money Concepts [LuxAlgo]» (pegada por el usuario, CC BY-NC-SA 4.0) reproducida en Python. Fijado antes de mirar:
- leg(size): pivote alto confirmado cuando high[size] > máximo de las `size` velas siguientes; bajo igual (con lag = size).
- Estructura swing (size 50) e interna (size 5): sesgo alcista cuando el CIERRE cruza por encima del último pivote alto
  no cruzado (BOS/CHoCH), bajista cuando cruza por debajo del último pivote bajo. Interna: solo si su pivote ≠ el swing.
Variantes: (A) solo a favor de la estructura SWING; (B) a favor de SWING e INTERNA a la vez. M15, NQ / ES / oro, costes base.
Regla: dev > 0 y val > 0 con n_val >= 30; prueba 2025-26 y forward aparte."""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_orderflow_hinojosa as H

def estructura(b, size):
    Hh, Ll, C = b.high.to_numpy(), b.low.to_numpy(), b.close.to_numpy()
    n = len(C); leg = 0; legs = np.zeros(n, int)
    ph = np.full(n, np.nan); pl = np.full(n, np.nan)      # pivotes confirmados en la vela i
    for i in range(size, n):
        if Hh[i - size] > Hh[i - size + 1:i + 1].max(): leg = 0
        elif Ll[i - size] < Ll[i - size + 1:i + 1].min(): leg = 1
        legs[i] = leg
        if legs[i] != legs[i - 1]:
            if leg == 1: pl[i] = Ll[i - size]
            else: ph[i] = Hh[i - size]
    return ph, pl

def sesgo(b):
    C = b.close.to_numpy(); n = len(C)
    sph, spl = estructura(b, 50); iph, ipl = estructura(b, 5)
    out_s = np.zeros(n, int); out_i = np.zeros(n, int)
    st = dict(sh=np.nan, sl=np.nan, shx=False, slx=False, ih=np.nan, il=np.nan, ihx=False, ilx=False, bs=0, bi=0)
    prev = dict(sh=np.nan, sl=np.nan, ih=np.nan, il=np.nan)
    for i in range(1, n):
        for k, arr in (("sh", sph), ("sl", spl), ("ih", iph), ("il", ipl)):
            prev[k] = st[k]
            if not np.isnan(arr[i]): st[k] = arr[i]; st[k + "x"] = False
        def cruza_arriba(k): return not np.isnan(st[k]) and C[i] > st[k] and C[i - 1] <= (prev[k] if not np.isnan(prev[k]) else st[k])
        def cruza_abajo(k): return not np.isnan(st[k]) and C[i] < st[k] and C[i - 1] >= (prev[k] if not np.isnan(prev[k]) else st[k])
        # interna primero (como en LuxAlgo), con la condición de pivote distinto del swing
        if cruza_arriba("ih") and not st["ihx"] and st["ih"] != st["sh"]: st["ihx"] = True; st["bi"] = 1
        if cruza_abajo("il") and not st["ilx"] and st["il"] != st["sl"]: st["ilx"] = True; st["bi"] = -1
        if cruza_arriba("sh") and not st["shx"]: st["shx"] = True; st["bs"] = 1
        if cruza_abajo("sl") and not st["slx"]: st["slx"] = True; st["bs"] = -1
        out_s[i], out_i[i] = st["bs"], st["bi"]
    return out_s, out_i

def simular(b, name, permitido):
    cfg = H.INSTR[name]; pv, tick, margen = cfg["pv"], cfg["tick"], cfg["margen"]
    Hh, Ll = b.high.to_numpy(), b.low.to_numpy()
    hh = b.index.hour.to_numpy() * 60 + b.index.minute.to_numpy(); cerrado = (hh >= 960) & (hh < 1080)
    sig = sorted([(i, -1, e, s + margen) for i, e, s in H.senales(b, -1)] + [(i, 1, e, s - margen) for i, e, s in H.senales(b, 1)])
    tr, libre = [], 0
    for i, lado, e, st in sig:
        if i < libre or cerrado[i] or not permitido(i, lado): continue
        r = abs(e - st)
        if r <= 0: continue
        tp = e + lado * 2 * r; fill = None
        for j in range(i + 1, min(i + 33, len(Hh))):
            if cerrado[j]: continue
            if (Hh[j] >= e) if lado == -1 else (Ll[j] <= e): fill = j; break
            if (Hh[j] >= st) if lado == -1 else (Ll[j] <= st): break
        if fill is None: continue
        res, k = None, fill
        while k < len(Hh):
            if (Hh[k] >= st) if lado == -1 else (Ll[k] <= st): res = -(r + 2 * tick); break
            if k > fill and ((Ll[k] <= tp) if lado == -1 else (Hh[k] >= tp)): res = 2 * r; break
            k += 1
        if res is None: break
        usd = res * pv - 2 * H.FIJO
        tr.append(dict(date=b.index[fill].tz_localize(None), usd=usd, R=usd / (r * pv), gana=res > 0, r_pts=r,
                       hora_it=b.index[fill].tz_convert("Europe/Rome").hour))
        libre = k + 1
    return pd.DataFrame(tr)

res = {}
for name in H.INSTR:
    b = H.barras(name); bs, bi = sesgo(b)
    for nom, perm in (("estructura swing LuxAlgo", lambda i, l: bs[i] == l),
                      ("swing + interna LuxAlgo", lambda i, l: bs[i] == l and bi[i] == l)):
        d = simular(b, name, perm); r = H.resumen(d); res[f"{name} | {nom}"] = r
        print(f"{name} | {nom} |", " ".join(f"{p} {r[p].get('usd_op', 0):+.1f}$ ({r[p].get('n', 0)}, {r[p].get('acierto', 0)}%)" for p in ("dev", "val", "test", "fwd")), "| pasa", r["pasa"], flush=True)
