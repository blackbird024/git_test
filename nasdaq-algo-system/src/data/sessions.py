"""Velas agregadas de la sesión regular (RTH) sin mirar al futuro: cada vela usa solo minutos ya cerrados."""
from __future__ import annotations

import pandas as pd

ET = "America/New_York"


def rth(df: pd.DataFrame) -> pd.DataFrame:
    """Filtra 09:30-16:00 ET (las medias jornadas terminan antes: se respeta lo que haya en los datos)."""
    et = df.index.tz_convert(ET)
    m = et.hour * 60 + et.minute
    out = df[(m >= 570) & (m < 960)].copy()
    out["session"] = out.index.tz_convert(ET).date
    return out


def resample(df_rth: pd.DataFrame, minutos: int) -> pd.DataFrame:
    """Agrega a N minutos alineado a las 09:30 ET. La marca de tiempo es el INICIO de la vela; la vela solo es
    utilizable cuando ha cerrado (inicio + N minutos)."""
    et = df_rth.index.tz_convert(ET)
    base = (et.hour * 60 + et.minute - 570) // minutos
    x = df_rth.assign(bloque=base.to_numpy(), inicio=df_rth.index)
    out = x.groupby(["session", "bloque"]).agg(open=("open", "first"), high=("high", "max"), low=("low", "min"),
                                               close=("close", "last"), volume=("volume", "sum"),
                                               instrument_id=("instrument_id", "last"), inicio=("inicio", "first"))
    out = out.reset_index()
    # marca de tiempo = inicio teórico del bloque (09:30 + N·bloque) en ET convertido a UTC
    t0 = pd.to_datetime(out["session"].astype(str)).dt.tz_localize(ET) + pd.to_timedelta(570 + minutos * out["bloque"], unit="min")
    out.index = pd.DatetimeIndex(t0.dt.tz_convert("UTC"), name="ts")
    return out.drop(columns=["inicio"])
