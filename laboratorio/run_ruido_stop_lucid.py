"""Zona de ruido con stop 50 pts en Lucid Trading 50K (reglas de webs de terceros, NO verificadas en Lucid):
objetivo 3.000 $, MLL 2.000 $ trailing de fin de día (tope supuesto en 50.000 como Topstep), límite personal 300 $/día.
LucidFlex: sin límite diario, consistencia 50 % en evaluación. LucidPro: límite diario 1.200 $, sin consistencia."""
import sys
from dataclasses import replace
from pathlib import Path
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_ruido_stop import noise_stop, tabla
from data.loaders import sessions
from execution_costs.costs import mnq
from risk.topstep import Rules, attempt

c = mnq("base"); S = [s for s in sessions() if s.date.year >= 2018]; cal = [pd.Timestamp(s.date) for s in S]
base = Rules.load()
cuentas = {"LucidFlex": replace(base, dll=1e9, consistency=0.50), "LucidPro": replace(base, dll=1200, consistency=1.0),
           "Topstep (ref.)": base}
for sp in (50, 75):
    d = tabla(noise_stop(S, c, sp), c)
    for n in (1, 2):
        by = {x: [] for x in cal}
        for r in d.itertuples():
            by[r.date].append((n * r.net, n * (r.mae - 2 * c.fixed_per_side)))
        days = [by[x] for x in cal]
        for lab, a in (("2022-2026", "2022-01-01"), ("2018-2026", "2018-01-01")):
            idx = [i for i, x in enumerate(cal) if x >= pd.Timestamp(a)][:-60]
            for name, R in cuentas.items():
                rr = pd.DataFrame([attempt(days[i:], R) for i in idx], columns=["res", "dias"])
                ok = rr[rr.res == "aprobado"]
                print(f"stop {sp} | {n} MNQ | {lab} | {name:15s} | aprueba {100*(rr.res=='aprobado').mean():5.1f} % | pierde {100*(rr.res=='suspendido').mean():5.1f} % | días {ok.dias.median()}")
