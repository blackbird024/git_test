"""Ingesta de datos OHLCV de 1 minuto a un formato canónico.

Formato canónico: índice DatetimeIndex en UTC (nombre 'ts', inicio de la vela), columnas
open, high, low, close (float64), volume (int64), instrument_id (int64, contrato subyacente del continuo).
Fuentes: pickle de Databento (ya descargado), CSV o Parquet. Nunca se modifica el fichero original.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

CANON = ["open", "high", "low", "close", "volume", "instrument_id"]


def _canon(df: pd.DataFrame) -> pd.DataFrame:
    if not isinstance(df.index, pd.DatetimeIndex):
        for c in ("ts", "ts_event", "timestamp", "datetime", "time"):
            if c in df.columns:
                df = df.set_index(c)
                break
        df.index = pd.to_datetime(df.index, utc=True)
    if df.index.tz is None:
        raise ValueError("Marcas de tiempo sin zona horaria: indique la zona en el fichero (no se asume ninguna).")
    df = df.copy()
    df.index = df.index.tz_convert("UTC")
    df.index.name = "ts"
    if "instrument_id" not in df.columns:
        df["instrument_id"] = -1
    out = df[CANON].astype({"open": "float64", "high": "float64", "low": "float64", "close": "float64",
                            "volume": "int64", "instrument_id": "int64"})
    return out.sort_index()


def load_file(path: str | Path, symbol: str | None = None) -> pd.DataFrame:
    p = Path(path)
    if p.suffix == ".pkl":
        df = pd.read_pickle(p)
    elif p.suffix == ".parquet":
        df = pd.read_parquet(p)
    elif p.suffix == ".csv":
        df = pd.read_csv(p)
    else:
        raise ValueError(f"Formato no soportado: {p.suffix}")
    if symbol is not None and "symbol" in df.columns:
        df = df[df["symbol"].astype(str) == symbol]
    return _canon(df)


def load_sources(sources: list[dict], base: Path) -> pd.DataFrame:
    """Une varias fuentes del mismo instrumento. Si se solapan, se conserva la primera aparición y se informa."""
    parts = [load_file(base / s["path"], s.get("symbol")) for s in sources]
    df = pd.concat(parts).sort_index()
    dup = df.index.duplicated(keep="first")
    df.attrs["solapes_eliminados"] = int(dup.sum())
    return df[~dup]
