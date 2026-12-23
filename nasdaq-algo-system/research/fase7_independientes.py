"""Fase 7 · pruebas INDEPENDIENTES por estrategia. Fijado ANTES de mirar resultados (no se cambia después):
- Motor: llenado a la apertura siguiente, 2 ticks/lado (también en objetivo) + 0,75 $/lado, 1 MNQ, cierre 15:55 ET.
- ORB: rango 5/15/30 min × entrada inmediata/retesteo × (stop en el otro lado / en la mitad), objetivo 2R,
  ruptura con vela de 5 min, última entrada 12:00 ET, 1 señal por día.
- Banda de ruido: σ por hora del día / ATR / volatilidad realizada, m = 1, stop 50 / objetivo 100, salida por
  banda/media, última entrada 12:00 (ventana pedida), 13:00 y 15:30 (original).
- VWAP como entrada: tendencia (cambio de aceptación con pendiente) 50/100 y reversión (> 2σ, objetivo el VWAP,
  stop 50), última entrada 12:00.
Periodos: 2018-19 · 2020-22 · 2023-24 (desarrollo) · 2025-26 (prueba). Criterio previo: PF > 1 en los tres
periodos de desarrollo para pasar a la fase 8; PF ≥ 1,30 global es el objetivo del proyecto."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from src.backtesting.adapters import NoiseStrategyGen, ORBStrategy, VWAPStrategy
from src.backtesting.engine import EngineConfig, run
from src.backtesting.metrics import summary
from src.data.days import session_matrices
from src.strategies.noise_band import NoiseParams
from src.strategies.orb import ORBParams

D = session_matrices(ROOT / "data/processed/NQ_1m.parquet")
SES = [d for d, x in D.items() if x["n"] == 390]
ENG = EngineConfig(fill="next_open")
PER = [("2018-19", "2018-01-01", "2019-12-31"), ("2020-22", "2020-01-01", "2022-12-31"),
       ("2023-24", "2023-01-01", "2024-12-31"), ("2025-26", "2025-01-01", "2026-12-31")]
variantes = []
for orm in (5, 15, 30):
    for model in ("immediate", "retest"):
        for stop in ("range", "mid"):
            variantes.append((f"ORB {orm}m {'inmediata' if model == 'immediate' else 'retesteo'} stop {'rango' if stop == 'range' else 'mitad'}",
                              lambda orm=orm, model=model, stop=stop: ORBStrategy(ORBParams(or_minutes=orm, model=model, stop=stop, target_r=2.0))))
for meth, nm in (("tod", "hora del día"), ("atr", "ATR"), ("rv", "vol. realizada")):
    for le in (720, 780, 930):
        variantes.append((f"Ruido σ {nm} última {le // 60}:{le % 60:02d}",
                          lambda meth=meth, le=le: NoiseStrategyGen(NoiseParams(method=meth, last_entry=le))))
variantes += [("VWAP tendencia 50/100", lambda: VWAPStrategy("trend")), ("VWAP reversión 2σ", lambda: VWAPStrategy("revert"))]

filas = []
for nombre, mk in variantes:
    t = run(D, mk(), ENG)
    if t.empty:
        continue
    s = pd.to_datetime(t.session)
    pf = []
    for _, a, b in PER:
        x = t[(s >= a) & (s <= b)].pnl
        pf.append(round(x[x > 0].sum() / -x[x <= 0].sum(), 2) if (x <= 0).any() else np.inf)
    g = summary(t, all_sessions=[d for d in SES if d >= t.session.min()])
    pasa = all(p > 1 for p in pf[:3])
    filas.append([nombre] + pf + [round(g["profit_factor"], 2), g["trades"], round(g["net"]), round(g["max_dd"]),
                                  round(g["win_rate"], 1), round(g["sharpe"], 2), g["max_consec_losses"], "✅" if pasa else "❌"])
    print(filas[-1], flush=True)
T = pd.DataFrame(filas, columns=["variante", "PF 18-19", "PF 20-22", "PF 23-24", "PF 25-26 (prueba)", "PF total", "ops",
                                 "neto $", "caída máx $", "acierto %", "Sharpe", "racha", "pasa desarrollo"])
(ROOT / "research/reports/fase7_independientes.md").write_text(
    "# Fase 7 · estrategias por separado (NQ 2018-2026, 1 MNQ, costes y llenado a la apertura siguiente)\n\n"
    + (__doc__ or "") + "\n\n" + T.to_markdown(index=False) + "\n")
T.to_csv(ROOT / "research/reports/fase7_independientes.csv", index=False)
