import numpy as np

from src.strategies.ema_vwap import EMAVWAPParams, decide


def x_base(c, ef, es, vw):
    n = len(c)
    return {"c": np.array(c, float), "ef": np.array(ef, float), "es": np.array(es, float), "atr": np.full(n, 10.0),
            "vwap": np.array(vw, float), "slope": np.full(n, 1.0), "warm": True}


def test_cruce_alcista_con_vwap():
    x = x_base([100] * 8, [9] * 6 + [11, 12], [10] * 8, [95] * 8)
    act, (d, stop, tgt) = decide(x, 6, 0, EMAVWAPParams(stop_mode="atr", stop_atr=1.5, target_r=2))
    assert act == "enter" and d == 1 and stop == 85 and tgt == 130


def test_filtro_vwap_bloquea():
    x = x_base([100] * 8, [9] * 6 + [11, 12], [10] * 8, [105] * 8)     # precio bajo el VWAP → no largo
    assert decide(x, 6, 0, EMAVWAPParams())[0] is None
    assert decide(x, 6, 0, EMAVWAPParams(vwap_filter=False))[0] == "enter"


def test_salida_por_cruce_contrario_y_horario():
    x = x_base([100] * 8, [11] * 6 + [9, 9], [10] * 8, [95] * 8)
    assert decide(x, 6, 1, EMAVWAPParams())[0] == "exit"
    assert decide(x, 6, 1, EMAVWAPParams(exit_on_cross=False))[0] is None
    y = x_base([100] * 40, [9] * 35 + [11] * 5, [10] * 40, [95] * 40)  # cruce a las 12:30 ET (vela 35) > 12:00
    assert decide(y, 35, 0, EMAVWAPParams(last_entry=720))[0] is None
