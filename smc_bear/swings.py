"""Detección incremental de swings (fractal izquierda/derecha).

Un swing en el índice ``i`` solo se conoce cuando cierra la vela ``i + right``;
``confirmed_at`` registra ese momento para evitar sesgo de anticipación.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from .models import Candle, iso


@dataclass(frozen=True)
class Swing:
    kind: str            # "high" | "low"
    price: float
    index: int           # índice de la vela del swing en la serie del detector
    time: datetime       # open_time de la vela del swing
    confirmed_at: datetime  # close_time de la vela que lo confirma

    def to_dict(self) -> dict:
        return {"kind": self.kind, "price": self.price, "index": self.index,
                "time": iso(self.time), "confirmed_at": iso(self.confirmed_at)}


class SwingDetector:
    def __init__(self, left: int, right: int, tie_rule: str):
        if left < 1 or right < 1:
            raise ValueError("left y right deben ser >= 1")
        if tie_rule not in ("strict", "non_strict"):
            raise ValueError("tie_rule debe ser 'strict' o 'non_strict'")
        self.left = left
        self.right = right
        self.strict = tie_rule == "strict"
        self.highs: list[Swing] = []
        self.lows: list[Swing] = []
        self._bars: list[Candle] = []

    def update(self, bar: Candle) -> list[Swing]:
        """Añade una vela cerrada y devuelve los swings confirmados en su cierre."""
        self._bars.append(bar)
        i = len(self._bars) - 1 - self.right
        if i < self.left:
            return []
        c = self._bars[i]
        neigh = self._bars[i - self.left:i] + self._bars[i + 1:i + 1 + self.right]
        if self.strict:
            is_high = all(c.high > b.high for b in neigh)
            is_low = all(c.low < b.low for b in neigh)
        else:
            is_high = all(c.high >= b.high for b in neigh)
            is_low = all(c.low <= b.low for b in neigh)
        out = []
        if is_high:
            s = Swing("high", c.high, i, c.open_time, bar.close_time)
            self.highs.append(s)
            out.append(s)
        if is_low:
            s = Swing("low", c.low, i, c.open_time, bar.close_time)
            self.lows.append(s)
            out.append(s)
        return out
