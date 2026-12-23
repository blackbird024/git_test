"""Fase 6 · el motor por eventos con la banda de ruido original (50/100, salida por banda/media, 1 MNQ, 2 ticks/lado +
0,75 $/lado). Se comparan: (a) llenado al cierre y stop/objetivo con velas de 1 min; (b) llenado a la apertura
siguiente (más realista). Referencia del laboratorio (velas de 5 min): +29.208 $."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from src.backtesting.adapters import NoiseStrategy
from src.backtesting.engine import EngineConfig, run
from src.backtesting.metrics import summary
from src.data.days import session_matrices
D = {d: x for d, x in session_matrices(ROOT / "data/processed/NQ_1m.parquet").items()}
for nombre, eng in (("cierre de la vela", EngineConfig()), ("apertura siguiente", EngineConfig(fill="next_open"))):
    t = run(D, NoiseStrategy(), eng)
    ses = [d for d, x in D.items() if x['n'] == 390 and d >= t.session.min()]
    s = summary(t, all_sessions=ses)
    print(f"{nombre:20s} ops {s['trades']} neto {s['net']:+.0f} PF {s['profit_factor']:.2f} acierto {s['win_rate']:.1f}% DD {s['max_dd']:.0f} Sharpe {s['sharpe']:.2f} Sortino {s['sortino']:.2f} ops/día {s['trades_per_day']:.2f} racha {s['max_consec_losses']}")
