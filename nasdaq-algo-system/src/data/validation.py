"""Validación de datos de 1 minuto: duplicados, OHLC, zona horaria, huecos por sesión, vencimientos."""
from __future__ import annotations

from dataclasses import dataclass, field

import exchange_calendars as xc
import numpy as np
import pandas as pd

ET = "America/New_York"


@dataclass
class Informe:
    filas: int = 0
    desde: str = ""
    hasta: str = ""
    duplicados: int = 0
    ohlc_incoherente: int = 0
    precios_no_positivos: int = 0
    nan: int = 0
    tz_ok: bool = True
    sesiones: int = 0
    sesiones_completas: int = 0
    minutos_rth_faltantes: int = 0
    peores_sesiones: list = field(default_factory=list)
    vencimientos: list = field(default_factory=list)
    saltos_en_vencimiento_pts: list = field(default_factory=list)
    solapes_eliminados: int = 0


def comprobaciones_basicas(df: pd.DataFrame, inf: Informe) -> None:
    inf.filas = len(df)
    inf.desde, inf.hasta = str(df.index.min()), str(df.index.max())
    inf.duplicados = int(df.index.duplicated().sum())
    o, h, l, c = (df[k] for k in ("open", "high", "low", "close"))
    inf.ohlc_incoherente = int(((h < np.maximum(o, c)) | (l > np.minimum(o, c)) | (h < l)).sum())
    inf.precios_no_positivos = int((df[["open", "high", "low", "close"]] <= 0).any(axis=1).sum())
    inf.nan = int(df[["open", "high", "low", "close"]].isna().sum().sum())
    inf.tz_ok = str(df.index.tz) == "UTC"


def huecos_rth(df: pd.DataFrame, inf: Informe, calendario: str = "XNYS") -> pd.DataFrame:
    """Minutos sin vela dentro del horario regular de cada sesión del calendario (incluye medias jornadas).
    En NQ un minuto sin vela significa que no hubo operaciones; se informa, no se rellena."""
    cal = xc.get_calendar(calendario)
    sch = cal.schedule.loc[str(df.index.min().date()):str(df.index.max().date())]
    idx = df.index
    filas = []
    for d, row in sch.iterrows():
        a, b = row["open"], row["close"]            # UTC, horario oficial del día (DST incluido)
        esperado = int((b - a).total_seconds() // 60)
        n = int(((idx >= a) & (idx < b)).sum())
        filas.append((d.date(), esperado, n, esperado - n))
    t = pd.DataFrame(filas, columns=["sesion", "esperado", "presentes", "faltan"])
    inf.sesiones = len(t)
    inf.sesiones_completas = int((t.faltan == 0).sum())
    inf.minutos_rth_faltantes = int(t.faltan.clip(lower=0).sum())
    inf.peores_sesiones = [(str(r.sesion), int(r.faltan)) for r in t.nlargest(5, "faltan").itertuples()]
    return t


def vencimientos(df: pd.DataFrame, inf: Informe) -> None:
    """Cambios de contrato en el continuo y salto de precio en ese minuto (precios sin ajustar)."""
    ins = df["instrument_id"].to_numpy()
    k = np.nonzero(ins[1:] != ins[:-1])[0] + 1
    inf.vencimientos = [str(df.index[i]) for i in k]
    c = df["close"].to_numpy()
    inf.saltos_en_vencimiento_pts = [round(float(c[i] - c[i - 1]), 2) for i in k]


def validar(df: pd.DataFrame) -> tuple[Informe, pd.DataFrame]:
    inf = Informe(solapes_eliminados=int(df.attrs.get("solapes_eliminados", 0)))
    comprobaciones_basicas(df, inf)
    t = huecos_rth(df, inf)
    vencimientos(df, inf)
    return inf, t
