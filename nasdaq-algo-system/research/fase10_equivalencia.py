"""Fase 10-11 · el motor incremental (vela a vela, como en vivo) debe dar lo mismo que el motor de backtest con la
misma configuración (1 MNQ fijo, llenado al cierre, stop con deslizamiento y objetivo sin él, última entrada 13:00).
Después se reproduce 2025-26 en PAPEL con tamaño por riesgo 0,25 % y límites diarios, guardando el diario y las
alertas (modo simulado si no hay credenciales de Telegram)."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from src.backtesting.adapters import NoiseStrategyGen
from src.backtesting.engine import EngineConfig, RiskConfig, run
from src.backtesting.metrics import summary
from src.data.days import session_matrices
from src.execution.paper_trading import replay
from src.risk.manager import RiskLimits, RiskManager
from src.strategies.noise_band import NoiseParams
D = session_matrices(ROOT / "data/processed/NQ_1m.parquet")
ses = [d for d in sorted(D) if d >= pd.Timestamp("2025-01-01")]
bt = run({d: D[d] for d in sorted(D)}, NoiseStrategyGen(NoiseParams(last_entry=780)), EngineConfig(fill="close", tp_slippage=False))
bt = bt[pd.to_datetime(bt.session) >= "2025-01-01"]
fijo = RiskManager(RiskLimits(risk_per_trade_pct=100, max_contracts=1, max_trades_per_day=99, max_consecutive_losses=99, max_daily_loss_pct=100), 50_000)
e = replay(D, ses, fijo, alerts=False, modo="BACKTEST", db=ROOT / "research/cache/equiv.sqlite")
lv = pd.DataFrame(e.closed)
print(f"Equivalencia 2025-26 · backtest: {len(bt)} ops {bt.pnl.sum():+.0f} $ · motor en vivo: {len(lv)} ops {lv.pnl.sum():+.0f} $")
rm = RiskManager(RiskLimits(), 50_000)                  # 0,25 % por operación, 1 % diario, 3 ops, 2 pérdidas seguidas
db = ROOT / "data/journal.sqlite"
if db.exists(): db.unlink()
e2 = replay(D, ses, rm, alerts=True, modo="PAPEL")
pp = pd.DataFrame(e2.closed)
print(f"PAPEL (reproducción 2025-26, riesgo 0,25 %, límites por defecto): {len(pp)} ops, neto {pp.pnl.sum():+.0f} $, "
      f"contratos medios {pp.contratos.mean():.1f}, saldo final {rm.equity:,.0f} $")
