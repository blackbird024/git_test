"""Zona de ruido SIMPLIFICADA (+ «semanal»: la tabla original calculada el lunes y fija toda la semana) (idea del usuario: marcarla más fácil). Fijado antes de mirar:
Ruido a la vela k = D × sqrt((k+1)/78), con D = un solo número por día:
  (a) D = media de 14 días de |cierre 16:00 / apertura 9:30 − 1|   (movimiento medio del día completo)
  (b) D = media de 14 días de (máximo − mínimo) / apertura, × 0,5  (medio rango del día)
Todo lo demás igual (stop 50 / objetivo 100, media del día, reentradas). Comparación con la banda original."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_ruido_objetivo as RO
from data.loaders import sessions, bars5
from execution_costs.costs import mnq
from run_ruido_stop import tabla
from run_ruido_mejoras import medir, dd, racha

def run(S, c, modo):
    out, hist, pc = [], [], None
    raiz = np.sqrt(np.arange(1, 79) / 78)
    semana = None
    for s in S:
        b = bars5(s); full = len(b) == 78 and not np.isnan(b[:, 3]).any()
        if full and len(hist) >= 14 and pc is not None:
            if modo == "original":
                sig = np.mean([h[0] for h in hist[-14:]], axis=0)
            elif modo == "semanal":                       # tabla calculada el lunes y fija toda la semana
                if s.date.dayofweek == 0 or semana is None:
                    semana = np.mean([h[0] for h in hist[-14:]], axis=0)
                sig = semana
            else:
                D = np.mean([h[1] if modo == "a" else h[2] for h in hist[-14:]])
                sig = D * raiz
            out += RO._day(s, b, sig, pc, c, 100)
        if full:
            o = b[0, 0]
            hist.append((np.abs(b[:, 3] / o - 1), abs(b[-1, 3] / o - 1), 0.5 * (b[:, 1].max() - b[:, 2].min()) / o))
        last = b[~np.isnan(b[:, 3])]; pc = last[-1, 3] if len(last) else pc
    return out

c = mnq("base"); S = [s for s in sessions() if s.date.year >= 2018]
for modo in ("original", "semanal", "a", "b"):
    d = tabla(run(S, c, modo), c); r = medir(d); x = d.net.to_numpy()
    print(f"{modo:8s} | " + " ".join(f"{p} {r[p]['media']:+.2f} ({r[p]['n']})" for p in ("dev","val","test","fwd")),
          f"| acierto {100*(x>0).mean():.0f}% | total {x.sum():.0f} DD {dd(x):.0f} racha {racha(x)} | años+ {(d.groupby(d.date.dt.year).net.sum()>0).sum()}/9", flush=True)
# valores actuales de D para el ejemplo
