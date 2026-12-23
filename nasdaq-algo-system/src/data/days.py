"""Matrices por sesión (390 minutos RTH × open, high, low, close, volume) desde el parquet validado.
Las sesiones sin horario regular (días de vencimiento trimestral) y las medias jornadas se marcan aparte."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

ET = "America/New_York"


def session_matrices(parquet: str | Path, start: str | None = None):
    df = pd.read_parquet(parquet)
    et = df.index.tz_convert(ET)
    m = et.hour * 60 + et.minute
    sel = (m >= 570) & (m < 960)
    df = df[sel]; et = et[sel]; m = m[sel]
    ses = pd.Index(et.date)
    out = {}
    arr = df[["open", "high", "low", "close", "volume"]].to_numpy(float)
    ins = df["instrument_id"].to_numpy()
    pos = (m - 570).to_numpy()
    for d, idx in pd.Series(np.arange(len(df)), index=ses).groupby(level=0):
        if start and str(d) < start:
            continue
        ii = idx.to_numpy()
        mat = np.full((390, 5), np.nan)
        mat[pos[ii]] = arr[ii]
        out[pd.Timestamp(d)] = {"m": mat, "instrument_id": int(ins[ii][-1]), "n": len(ii)}
    return out
