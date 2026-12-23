"""Fase 8 · validación de la banda de ruido. Fijado ANTES de mirar:
1. Rejilla de variantes (27): σ ∈ {hora del día, ATR, vol. realizada} × última entrada ∈ {12:00, 13:00, 15:30}
   × multiplicador ∈ {0,8, 1,0, 1,2}; stop 50 / objetivo 100; motor con llenado a la apertura siguiente.
2. Walk-forward anclado 2020→2026: cada año se opera con la variante de mejor PF en los años ANTERIORES.
3. Sensibilidad (σ hora del día, última 13:00, m = 1): stop {40, 50, 60} × objetivo {80, 100, 120}.
4. Bootstrap del PF (IC 95 %) y Monte Carlo por bloques de 20 días (año de 252 sesiones) para 3 variantes de referencia.
5. Estrés de costes: +1 y +2 ticks por lado, y comisión doble (+0,75 $/lado).
Criterio: la estrategia se considera validada si el walk-forward fuera de muestra tiene PF > 1,10 y el IC 95 % del
PF de la variante elegida no incluye 1,0, y sigue PF > 1 con +1 tick por lado."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from src.backtesting.adapters import NoiseStrategyGen
from src.backtesting.engine import EngineConfig, run
from src.backtesting.validation import block_bootstrap_daily, bootstrap_pf_ci, pf, stress_costs, walk_forward
from src.data.days import session_matrices
from src.strategies.noise_band import NoiseParams

CACHE = ROOT / "research/cache"; CACHE.mkdir(exist_ok=True)
D = session_matrices(ROOT / "data/processed/NQ_1m.parquet")
SES = [d for d, x in D.items() if x["n"] == 390]
ENG = EngineConfig(fill="next_open")
NOM = {"tod": "hora", "atr": "ATR", "rv": "VR"}


def corre(name, mk):
    f = CACHE / f"{name}.parquet"
    if f.exists():
        return pd.read_parquet(f)
    t = run(D, mk(), ENG); t.to_parquet(f); print("  hecho", name, len(t), round(t.pnl.sum()), flush=True); return t


grid = {}
for meth in ("tod", "atr", "rv"):
    for le in (720, 780, 930):
        for mu in (0.8, 1.0, 1.2):
            name = f"{NOM[meth]}_{le}_{mu}"
            grid[name] = corre(name, lambda meth=meth, le=le, mu=mu: NoiseStrategyGen(NoiseParams(method=meth, last_entry=le, mult=mu)))
out = ["# Fase 8 · validación de la banda de ruido", "", __doc__, ""]

# 1. rejilla
filas = []
for n, t in grid.items():
    y = pd.to_datetime(t.session).dt.year
    filas.append((n, len(t), round(pf(t.pnl.to_numpy()), 3), round(pf(t[y <= 2024].pnl.to_numpy()), 3),
                  round(pf(t[y >= 2025].pnl.to_numpy()), 3), round(t.pnl.sum())))
G = pd.DataFrame(filas, columns=["variante (σ_última_m)", "ops", "PF total", "PF 2018-24", "PF 2025-26", "neto $"])
out += ["## 1. Rejilla (27 variantes)", f"PF > 1 en 2025-26: {(G['PF 2025-26'] > 1).sum()} de 27 · PF total: mín {G['PF total'].min()}, "
        f"mediana {G['PF total'].median()}, máx {G['PF total'].max()}", "", G.to_markdown(index=False), ""]

# 2. walk-forward
oos, elec = walk_forward(grid, list(range(2020, 2027)))
p = oos.pnl.to_numpy()
eq = np.cumsum(p); ddv = (eq - np.maximum.accumulate(np.maximum(eq, 0))).min()
out += ["## 2. Walk-forward anclado (2020-2026 fuera de muestra)", "",
        pd.DataFrame(elec, columns=["año", "variante elegida con el pasado", "PF en entrenamiento"]).to_markdown(index=False), "",
        f"**Fuera de muestra: {len(p)} ops, PF {pf(p):.3f}, neto {p.sum():+.0f} $, caída máx. {ddv:.0f} $**", "",
        oos.groupby(pd.to_datetime(oos.session).dt.year).pnl.agg(["sum", "count"]).round(0).to_markdown(), ""]

# 3. sensibilidad stop/objetivo
sens = []
for sl in (40, 50, 60):
    for tp in (80, 100, 120):
        t = corre(f"sens_{sl}_{tp}", lambda sl=sl, tp=tp: NoiseStrategyGen(NoiseParams(method="tod", last_entry=780), sl, tp))
        sens.append((sl, tp, round(pf(t.pnl.to_numpy()), 3), round(t.pnl.sum())))
S = pd.DataFrame(sens, columns=["stop", "objetivo", "PF", "neto $"])
out += ["## 3. Sensibilidad stop/objetivo (σ hora, última 13:00)", "", S.pivot(index="stop", columns="objetivo", values="PF").to_markdown(), ""]

# 4-5. bootstrap, Monte Carlo y costes
ref = {"σ hora · 12:00": "hora_720_1.0", "σ hora · 13:00": "hora_780_1.0", "σ hora · 15:30": "hora_930_1.0", "σ VR · 13:00": "VR_780_1.0"}
filas = []
for etiqueta, n in ref.items():
    t = grid[n]; p = t.pnl.to_numpy()
    lo, med, hi = bootstrap_pf_ci(p, 3000)
    daily = t.groupby("session").pnl.sum().reindex(pd.Index([d for d in SES if d >= t.session.min()]), fill_value=0).to_numpy()
    tot, dd = block_bootstrap_daily(daily, 5000, 20, 252)
    c1, c2, cc = (pf(stress_costs(t, 1).to_numpy()), pf(stress_costs(t, 2).to_numpy()), pf(stress_costs(t, 0, extra_comm_per_side=0.75).to_numpy()))
    filas.append((etiqueta, round(pf(p), 3), f"{lo:.2f}-{hi:.2f}", round(100 * (tot < 0).mean(), 1), round(np.median(tot)),
                  round(np.percentile(dd, 5)), round(c1, 3), round(c2, 3), round(cc, 3)))
R = pd.DataFrame(filas, columns=["variante", "PF", "IC 95 % PF", "% años negativos (MC)", "año mediano $ (MC)",
                                 "peor caída anual P5 $ (MC)", "PF +1 tick/lado", "PF +2 ticks/lado", "PF comisión doble"])
out += ["## 4-5. Bootstrap, Monte Carlo (1 MNQ, años de 252 sesiones) y estrés de costes", "", R.to_markdown(index=False), ""]
txt = "\n".join(out); (ROOT / "research/reports/fase8_validacion.md").write_text(txt + "\n"); print(txt)
