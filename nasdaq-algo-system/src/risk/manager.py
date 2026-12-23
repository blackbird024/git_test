"""Gestión de riesgo: tamaño de posición con especificaciones del contrato, validación del stop, límites diarios y
reglas de cuentas de fondeo configurables (no se asume que todas las props usen las mismas reglas)."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

from src.data.specs import SPECS


class DDType(str, Enum):
    TRAILING_INTRADAY = "trailing_intraday"
    TRAILING_EOD = "trailing_eod"
    STATIC = "static"


@dataclass
class PropRules:
    nombre: str
    start_balance: float
    max_drawdown: float
    dd_type: DDType
    dd_lock_at: float | None = None          # saldo en el que el umbral deja de subir (p. ej. inicial + 100)
    daily_loss_limit: float | None = None
    profit_target: float | None = None
    consistency_max_day_share: float | None = None   # p. ej. 0,5 = ningún día > 50 % del beneficio


@dataclass
class RiskLimits:
    risk_per_trade_pct: float = 0.25
    max_daily_loss_pct: float = 1.0
    max_trades_per_day: int = 3
    max_consecutive_losses: int = 2
    max_contracts: int = 5
    commission_per_side: float = 0.75
    slippage_ticks_per_side: float = 2.0


@dataclass
class RiskManager:
    limits: RiskLimits
    equity: float
    symbol: str = "MNQ"
    prop: PropRules | None = None
    peak: float = field(init=False)
    day_pnl: float = 0.0
    day_trades: int = 0
    consec_losses: int = 0
    best_day: float = 0.0
    disabled_reason: str | None = None

    def __post_init__(self):
        self.peak = self.equity

    # ── tamaño
    def cost_per_contract(self) -> float:
        s = SPECS[self.symbol]
        return 2 * (self.limits.commission_per_side + self.limits.slippage_ticks_per_side * s.tick_value)

    def size(self, entry: float, stop: float) -> int:
        """Contratos = riesgo permitido / (puntos de stop × valor del punto + costes). 0 si el stop no es válido."""
        s = SPECS[self.symbol]
        pts = abs(entry - stop)
        if pts < s.tick_size or not self.can_trade():
            return 0
        risk_usd = self.equity * self.limits.risk_per_trade_pct / 100
        if self.prop:                                    # nunca arriesgar más que el margen que queda hasta el umbral
            risk_usd = min(risk_usd, max(self.margin_to_threshold() - 1, 0))
        n = int(risk_usd // (pts * s.point_value + self.cost_per_contract()))
        return max(0, min(n, self.limits.max_contracts))

    def risk_usd(self, entry: float, stop: float, n: int) -> float:
        return n * (abs(entry - stop) * SPECS[self.symbol].point_value + self.cost_per_contract())

    # ── cuenta de fondeo
    def threshold(self) -> float | None:
        if not self.prop:
            return None
        p = self.prop
        if p.dd_type == DDType.STATIC:
            return p.start_balance - p.max_drawdown
        t = self.peak - p.max_drawdown
        return min(t, p.dd_lock_at) if p.dd_lock_at is not None else t

    def margin_to_threshold(self) -> float:
        t = self.threshold()
        return float("inf") if t is None else self.equity - t

    # ── estado diario
    def can_trade(self) -> bool:
        return self.disabled_reason is None

    def on_trade_closed(self, pnl: float):
        self.equity += pnl; self.day_pnl += pnl; self.day_trades += 1
        self.consec_losses = self.consec_losses + 1 if pnl <= 0 else 0
        if self.prop and self.prop.dd_type == DDType.TRAILING_INTRADAY:
            self.peak = max(self.peak, self.equity)
        self._check()

    def _check(self):
        L = self.limits; start = self.equity - self.day_pnl
        if self.prop and self.equity <= self.threshold():
            self.disabled_reason = "CUENTA: umbral de pérdida máxima alcanzado"
        elif self.prop and self.prop.daily_loss_limit and self.day_pnl <= -self.prop.daily_loss_limit:
            self.disabled_reason = "CUENTA: límite de pérdida diaria"
        elif self.day_pnl <= -start * L.max_daily_loss_pct / 100:
            self.disabled_reason = "Pérdida diaria máxima alcanzada"
        elif self.day_trades >= L.max_trades_per_day:
            self.disabled_reason = "Máximo de operaciones del día"
        elif self.consec_losses >= L.max_consecutive_losses:
            self.disabled_reason = "Máximo de pérdidas seguidas"

    def end_of_day(self):
        if self.prop and self.prop.dd_type == DDType.TRAILING_EOD:
            self.peak = max(self.peak, self.equity)
        self.best_day = max(self.best_day, self.day_pnl)
        self.day_pnl = 0.0; self.day_trades = 0; self.consec_losses = 0
        if self.disabled_reason and not self.disabled_reason.startswith("CUENTA: umbral"):
            self.disabled_reason = None

    def prop_status(self) -> dict:
        if not self.prop:
            return {}
        prof = self.equity - self.prop.start_balance
        cons_ok = True
        if self.prop.consistency_max_day_share and prof > 0:
            cons_ok = self.best_day <= self.prop.consistency_max_day_share * prof
        return {"umbral": self.threshold(), "margen": self.margin_to_threshold(), "beneficio": prof,
                "objetivo_alcanzado": bool(self.prop.profit_target and prof >= self.prop.profit_target and cons_ok),
                "consistencia_ok": cons_ok}
