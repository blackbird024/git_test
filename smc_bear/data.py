"""Carga de CSV OHLC y remuestreo incremental M15 -> H4."""
from __future__ import annotations

import csv
import re
from datetime import datetime, timedelta, timezone
from typing import Iterable

from .models import Candle

M15 = timedelta(minutes=15)
H4 = timedelta(hours=4)


class DataError(Exception):
    pass


def parse_ts(raw: str) -> datetime:
    s = raw.strip()
    if re.fullmatch(r"\d+(\.\d+)?", s):
        x = float(s)
        if x > 1e11:  # milisegundos
            x /= 1000.0
        return datetime.fromtimestamp(x, tz=timezone.utc)
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def load_csv(path: str, timeframe: timedelta, timestamp_refers_to: str) -> list[Candle]:
    """Lee un CSV con columnas timestamp,open,high,low,close[,volume].

    Las marcas sin zona horaria se usan tal cual (no se convierten); todas las
    series deben estar en la misma zona horaria.
    """
    if timestamp_refers_to not in ("open", "close"):
        raise DataError("timestamp_refers_to debe ser 'open' o 'close'")
    out: list[Candle] = []
    with open(path, newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        if reader.fieldnames is None:
            raise DataError(f"{path}: fichero vacío")
        cols = {c.strip().lower(): c for c in reader.fieldnames}
        for need in ("timestamp", "open", "high", "low", "close"):
            if need not in cols:
                raise DataError(f"{path}: falta la columna '{need}'")
        for n, row in enumerate(reader, start=2):
            try:
                ts = parse_ts(row[cols["timestamp"]])
                o, h, l, c = (float(row[cols[k]]) for k in ("open", "high", "low", "close"))
                vol = float(row[cols["volume"]]) if "volume" in cols and row[cols["volume"]] not in (None, "") else 0.0
            except (ValueError, TypeError) as exc:
                raise DataError(f"{path}:{n}: fila inválida ({exc})") from exc
            if h < max(o, c) or l > min(o, c) or h < l:
                raise DataError(f"{path}:{n}: OHLC incoherente")
            ot = ts if timestamp_refers_to == "open" else ts - timeframe
            out.append(Candle(ot, ot + timeframe, o, h, l, c, vol))
    check_sorted(out, path)
    return out


def check_sorted(bars: list[Candle], name: str = "serie") -> None:
    for a, b in zip(bars, bars[1:]):
        if b.open_time <= a.open_time:
            raise DataError(f"{name}: marcas de tiempo no estrictamente crecientes en {b.open_time.isoformat()}")


def data_quality(bars: list[Candle], timeframe: timedelta) -> dict:
    gaps = [(a.close_time, b.open_time) for a, b in zip(bars, bars[1:]) if b.open_time != a.close_time]
    return {
        "bars": len(bars),
        "first": bars[0].open_time.isoformat() if bars else None,
        "last": bars[-1].close_time.isoformat() if bars else None,
        "gaps": len(gaps),
        "largest_gap_minutes": max(((b - a).total_seconds() / 60 for a, b in gaps), default=0),
        "timeframe_minutes": timeframe.total_seconds() / 60,
    }


class IncrementalH4Resampler:
    """Construye velas H4 a partir de M15 cerradas, sin ver el futuro.

    Una vela H4 se publica cuando llega la última M15 de su periodo o cuando
    llega una M15 de un periodo posterior. Su ``close_time`` es siempre el fin
    del periodo, por lo que el motor solo la usa cuando ese instante ya pasó.
    """

    def __init__(self, offset_minutes: int):
        self.offset = timedelta(minutes=offset_minutes)
        self._cur_key: datetime | None = None
        self._cur: list[Candle] = []
        self.ready: list[Candle] = []

    def _bucket_open(self, t: datetime) -> datetime:
        ref = datetime(1970, 1, 1, tzinfo=t.tzinfo) + self.offset
        n = (t - ref) // H4
        return ref + n * H4

    def _flush(self) -> None:
        if not self._cur:
            return
        bo = self._cur_key
        c = self._cur
        self.ready.append(Candle(
            open_time=bo, close_time=bo + H4, open=c[0].open,
            high=max(b.high for b in c), low=min(b.low for b in c), close=c[-1].close,
            volume=sum(b.volume for b in c), complete=(len(c) == int(H4 / M15)),
        ))
        self._cur = []
        self._cur_key = None

    def on_m15(self, bar: Candle) -> None:
        key = self._bucket_open(bar.open_time)
        if self._cur_key is not None and key != self._cur_key:
            self._flush()
        self._cur_key = key
        self._cur.append(bar)
        if bar.close_time >= key + H4:
            self._flush()


def resample_h4(m15: Iterable[Candle], offset_minutes: int) -> list[Candle]:
    """Versión por lotes (para verificación): solo velas H4 cerradas."""
    r = IncrementalH4Resampler(offset_minutes)
    for b in m15:
        r.on_m15(b)
    return list(r.ready)
