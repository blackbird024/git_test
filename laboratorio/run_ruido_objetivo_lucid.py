"""Zona de ruido stop 50 + objetivo 1:2 (100 pts), 1 MNQ, en Lucid (reglas de webs de terceros SIN verificar):
LucidFlex 50K (3.000 / MLL 2.000 EOD / consistencia 50 %), LucidPro 50K (3.000 / 2.000 / límite diario 1.200),
LucidFlex 25K (1.250 / 1.000, tope 25.100, consistencia 50 %). Referencias: APEX 50K y la versión sin objetivo."""
import sys
from dataclasses import replace
from pathlib import Path
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_ruido_objetivo as RO
from run_ruido_stop import tabla, apex
from data.loaders import sessions
from execution_costs.costs import mnq
from risk.topstep import Rules, attempt
c = mnq("base"); S = [s for s in sessions() if s.date.year >= 2018]; cal = [pd.Timestamp(s.date) for s in S]; B = Rules.load()
cuentas = {"LucidFlex 50K": lambda d: attempt(d, replace(B, dll=1e9, consistency=0.5)),
           "LucidPro 50K": lambda d: attempt(d, replace(B, dll=1200, consistency=1.0)),
           "LucidFlex 25K": lambda d: attempt(d, replace(B, start=25000, target=1250, mll=1000, mll_lock=25100, dll=1e9, consistency=0.5)),
           "APEX 50K (ref.)": apex}
for tgt in (100, None):
    d = tabla(RO.run(S, c, tgt), c)
    by = {q: [] for q in cal}
    for t in d.itertuples(): by[t.date].append((t.net, t.mae - 1.5))
    days = [by[q] for q in cal]
    for lab, a in (("2022-26", "2022-01-01"), ("2018-26", "2018-01-01")):
        idx = [i for i, q in enumerate(cal) if q >= pd.Timestamp(a)][:-60]
        for n, fn in cuentas.items():
            rr = pd.DataFrame([fn(days[i:]) for i in idx], columns=["r", "d"])
            print(f"{'1:2' if tgt else 'sin obj'} | {lab} | {n:16s} | aprueba {100*(rr.r=='aprobado').mean():5.1f} % | pierde {100*(rr.r=='suspendido').mean():5.1f} % | días {rr[rr.r=='aprobado'].d.median()}", flush=True)
