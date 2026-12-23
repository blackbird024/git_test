"""Señales explicables con todos los campos pedidos. La «calidad» NO es una probabilidad inventada: es el resultado
histórico FUERA DE MUESTRA (walk-forward) de la estrategia en el mismo régimen, con su número de operaciones."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field

import pandas as pd

from src.data.specs import SPECS


@dataclass
class TradeSignal:
    instrument: str
    timestamp_ny: str
    direction: str                      # LONG | SHORT
    strategy: str
    entry: float
    stop_loss: float
    take_profit: float | None
    risk_reward: str
    regime: str
    confirmations: list = field(default_factory=list)
    invalidation: str = ""
    contracts: int = 0
    risk_usd: float = 0.0
    quality: str = "sin calibrar"

    def to_dict(self):
        return asdict(self)

    def alert_text(self) -> str:
        return (f"NASDAQ ALGO SIGNAL\nInstrument: {self.instrument}\nDirection: {self.direction}\nStrategy: {self.strategy}\n"
                f"Entry: {self.entry:,.2f}\nSL: {self.stop_loss:,.2f}\nTP: {self.take_profit:,.2f}\n"
                f"Risk/Reward: {self.risk_reward}\nMarket Regime: {self.regime}\nContracts: {self.contracts} "
                f"(riesgo {self.risk_usd:,.0f} $)\nTimestamp: {self.timestamp_ny} NY\nSignal invalidation: {self.invalidation}\n"
                f"Calidad (histórico fuera de muestra): {self.quality}")


def calibrate_quality(oos_trades: pd.DataFrame, by: str = "regimen") -> dict:
    """Tabla de calidad por régimen a partir de operaciones fuera de muestra: acierto, PF y número de operaciones."""
    out = {}
    if by not in oos_trades:
        return out
    for k, g in oos_trades.groupby(by):
        p = g.pnl; gl = -p[p <= 0].sum()
        out[k] = f"{len(g)} ops fuera de muestra · acierto {100 * (p > 0).mean():.0f} % · PF {p[p > 0].sum() / gl:.2f}" if gl > 0 else f"{len(g)} ops"
    return out


def build_signal(symbol, ts_ny, direction, strategy, entry, stop, target, regime, confirmations, invalidation,
                 contracts, risk_usd, quality_table: dict | None = None) -> TradeSignal | None:
    """Valida la señal (stop al lado correcto y distinto de la entrada); devuelve None si no es válida → NO TRADE."""
    tick = SPECS[symbol].tick_size
    if direction == 1 and not stop < entry - tick / 2 or direction == -1 and not stop > entry + tick / 2:
        return None
    if target is not None and (target - entry) * direction <= 0:
        return None
    rr = f"1:{abs(target - entry) / abs(entry - stop):.1f}" if target is not None else "sin objetivo"
    q = (quality_table or {}).get(regime, "sin calibrar")
    return TradeSignal(symbol, ts_ny, "LONG" if direction == 1 else "SHORT", strategy, round(entry, 2), round(stop, 2),
                       None if target is None else round(target, 2), rr, regime, list(confirmations), invalidation,
                       contracts, round(risk_usd, 2), q)
