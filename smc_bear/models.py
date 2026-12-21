"""Estructuras de datos básicas."""
from __future__ import annotations

from dataclasses import dataclass, asdict
from datetime import datetime


@dataclass(frozen=True)
class Candle:
    """Vela OHLC. ``open_time``/``close_time`` delimitan el periodo [open, close)."""

    open_time: datetime
    close_time: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float = 0.0
    complete: bool = True  # False si la vela H4 remuestreada no tiene todas sus M15

    @property
    def bullish(self) -> bool:
        return self.close > self.open

    def to_dict(self) -> dict:
        d = asdict(self)
        d["open_time"] = self.open_time.isoformat()
        d["close_time"] = self.close_time.isoformat()
        return d


def iso(t: datetime | None) -> str | None:
    return t.isoformat() if t is not None else None
