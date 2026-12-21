"""Generador de datos SINTÉTICOS (paseo aleatorio con regímenes) para pruebas.

No representan ningún mercado real. Sirven solo para ejercitar el código.
"""
from __future__ import annotations

import csv
import random
from datetime import datetime, timezone

from .data import M15
from .models import Candle


def synthetic_m15(n_bars: int, seed: int, start: datetime | None = None, price: float = 100.0,
                  vol: float = 0.0015) -> list[Candle]:
    rng = random.Random(seed)
    t = start or datetime(2024, 1, 1, tzinfo=timezone.utc)
    out = []
    drift = 0.0
    regime_left = 0
    for _ in range(n_bars):
        if regime_left <= 0:
            drift = rng.choice([-1, -0.5, 0, 0.5, 1]) * vol * 0.25
            regime_left = rng.randint(50, 600)
        regime_left -= 1
        o = price
        c = o * (1 + drift + rng.gauss(0, vol))
        h = max(o, c) * (1 + abs(rng.gauss(0, vol * 0.5)))
        l = min(o, c) * (1 - abs(rng.gauss(0, vol * 0.5)))
        out.append(Candle(t, t + M15, round(o, 5), round(h, 5), round(l, 5), round(c, 5), 0.0))
        price = c
        t = t + M15
    return out


def write_csv(bars: list[Candle], path: str) -> None:
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["timestamp", "open", "high", "low", "close", "volume"])
        for b in bars:
            w.writerow([b.open_time.isoformat(), b.open, b.high, b.low, b.close, b.volume])
