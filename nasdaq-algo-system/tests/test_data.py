"""Pruebas de la capa de datos con marcos sintéticos mínimos (solo para verificar el código, no son datos de mercado)."""
import numpy as np
import pandas as pd
import pytest

from src.data.loader import _canon
from src.data.sessions import resample, rth
from src.data.specs import SPECS
from src.data.validation import Informe, comprobaciones_basicas, huecos_rth, vencimientos


def marco(ts, o, h, l, c, ins=None):
    idx = pd.DatetimeIndex(pd.to_datetime(ts, utc=True), name="ts")
    return pd.DataFrame({"open": o, "high": h, "low": l, "close": c, "volume": 1,
                         "instrument_id": ins if ins is not None else 1}, index=idx)


def test_specs_mnq():
    assert SPECS["MNQ"].point_value == 2.0 and SPECS["NQ"].point_value == 20.0


def test_sin_zona_horaria_falla():
    df = pd.DataFrame({"ts": ["2024-01-02 14:30"], "open": [1.0], "high": [1.0], "low": [1.0], "close": [1.0], "volume": [1]})
    df["ts"] = pd.to_datetime(df["ts"])
    with pytest.raises(ValueError):
        _canon(df.set_index("ts"))


def test_ohlc_incoherente_y_duplicados():
    df = marco(["2024-01-02 14:30", "2024-01-02 14:30", "2024-01-02 14:31"], [10, 10, 10], [11, 11, 9], [9, 9, 9], [10, 10, 10])
    inf = Informe(); comprobaciones_basicas(df, inf)
    assert inf.duplicados == 1 and inf.ohlc_incoherente == 1


def test_huecos_rth_y_media_jornada():
    # 2024-11-29 es media jornada (cierre 13:00 ET = 18:00 UTC): 210 minutos esperados
    ts = pd.date_range("2024-11-29 14:30", periods=200, freq="1min", tz="UTC")
    df = marco(ts, 1.0, 1.0, 1.0, 1.0)
    inf = Informe(); t = huecos_rth(df, inf)
    fila = t[t.sesion.astype(str) == "2024-11-29"].iloc[0]
    assert fila.esperado == 210 and fila.faltan == 10


def test_horario_de_verano():
    # 2024-03-11 (EE. UU. ya en horario de verano): la apertura 09:30 ET es 13:30 UTC
    ts = pd.date_range("2024-03-11 13:30", periods=390, freq="1min", tz="UTC")
    inf = Informe(); t = huecos_rth(marco(ts, 1.0, 1.0, 1.0, 1.0), inf)
    assert t[t.sesion.astype(str) == "2024-03-11"].iloc[0].faltan == 0


def test_vencimiento_detectado():
    df = marco(pd.date_range("2024-03-14 14:30", periods=4, freq="1min", tz="UTC"), 1.0, 2.0, 0.5, [100, 101, 150, 151], ins=[1, 1, 2, 2])
    inf = Informe(); vencimientos(df, inf)
    assert len(inf.vencimientos) == 1 and inf.saltos_en_vencimiento_pts == [49.0]


def test_resample_sin_mirar_al_futuro():
    ts = pd.date_range("2024-01-02 14:30", periods=10, freq="1min", tz="UTC")
    df = marco(ts, np.arange(10.0), np.arange(10.0) + 1, np.arange(10.0) - 1, np.arange(10.0) + 0.5)
    b = resample(rth(df), 5)
    assert len(b) == 2
    assert b.iloc[0].close == 4.5 and b.iloc[0].high == 5 and b.iloc[1].open == 5   # la 1.ª vela solo usa los minutos 0-4
