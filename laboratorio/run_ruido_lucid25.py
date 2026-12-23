"""Zona de ruido stop 50 (1 MNQ) en LucidFlex 25K. Reglas de webs de terceros, SIN verificar en Lucid: objetivo 1.250 $,
pérdida máxima 1.000 $ trailing de fin de día (tope supuesto en 25.100), sin límite diario, consistencia 50 % en
evaluación, límite personal 300 $/día (como en Topstep). Intento desde cada día, máx. 250 días."""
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
R = replace(Rules.load(), start=25000, target=1250, mll=1000, mll_lock=25100, dll=1e9, consistency=0.50)
d = tabla(noise_stop(S, c, 50), c)
by = {x: [] for x in cal}
for r in d.itertuples(): by[r.date].append((r.net, r.mae - 2 * c.fixed_per_side))
days = [by[x] for x in cal]
for lab, a in (("2022-2026", "2022-01-01"), ("2018-2026", "2018-01-01")):
    idx = [i for i, x in enumerate(cal) if x >= pd.Timestamp(a)][:-60]
    rr = pd.DataFrame([attempt(days[i:], R) for i in idx], columns=["res", "dias"])
    print(lab, "aprueba", round(100*(rr.res=="aprobado").mean(),1), "pierde", round(100*(rr.res=="suspendido").mean(),1),
          "sin resolver", round(100*(rr.res=="sin_resolver").mean(),1), "días mediana", rr[rr.res=="aprobado"].dias.median(),
          "días hasta perder", rr[rr.res=="suspendido"].dias.median())
