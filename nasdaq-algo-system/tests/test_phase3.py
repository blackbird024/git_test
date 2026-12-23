"""Pruebas de indicadores y ORB con series sintéticas pequeñas (verifican el código, no son datos de mercado)."""
import numpy as np

from src.indicators.core import adx, atr, ema, relative_volume, session_vwap
from src.strategies.orb import ORBParams, orb_signals


def test_ema_constante():
    assert np.allclose(ema(np.full(50, 3.0), 10), 3.0)


def test_atr_rango_fijo():
    h = np.full(100, 11.0); l = np.full(100, 9.0); c = np.full(100, 10.0)
    assert abs(atr(h, l, c, 14)[-1] - 2.0) < 1e-9


def test_vwap_se_reinicia_por_sesion():
    h = np.array([10, 10, 20, 20.0]); l = h.copy(); c = h.copy(); v = np.ones(4)
    vw, sd = session_vwap(h, l, c, v, np.array([0, 0, 1, 1]))
    assert vw[1] == 10 and vw[2] == 20 and sd[3] == 0


def test_vwap_causal():
    rng = np.random.default_rng(0); x = 100 + rng.normal(size=200).cumsum()
    a, _ = session_vwap(x, x, x, np.ones(200), np.zeros(200))
    b, _ = session_vwap(x[:120], x[:120], x[:120], np.ones(120), np.zeros(120))
    assert np.allclose(a[:120], b)                     # añadir datos futuros no cambia el pasado


def test_adx_tendencia():
    t = np.arange(200.0); a, pdi, mdi = adx(t + 1, t - 1, t, 14)
    assert a[-1] > 25 and pdi[-1] > mdi[-1]


def test_relvol_solo_pasado():
    vol = np.ones((25, 3)); vol[24] = 2.0; vol[22] = 100.0
    r = relative_volume(vol, 20)
    assert np.isnan(r[19]).all() and r[21, 0] == 1.0 and r[24, 0] < 2.0   # la sesión 22 entra en la media de la 24


def _dia(precios):
    p = np.asarray(precios, float)
    return np.column_stack([p, p + 0.25, p - 0.25, p, np.ones_like(p)])


def test_orb_inmediata_larga():
    m1 = _dia([100] * 15 + [100.5] * 4 + [103] + [104] * 40)      # rango 99,75-100,75; ruptura al cierre 103
    s = orb_signals("d", m1, ORBParams(or_minutes=15, tf=5, model="immediate", target_r=2))
    assert len(s) == 1 and s[0].direction == 1 and s[0].entry == 103 and s[0].stop == 99.75
    assert s[0].target == 103 + 2 * (103 - 99.75) and s[0].bar == 19


def test_orb_no_mira_al_futuro():
    base = [100] * 15 + [100.5] * 4 + [103] + [104] * 40
    a = orb_signals("d", _dia(base), ORBParams())
    b = orb_signals("d", _dia(base[:20] + [50] * 40), ORBParams())   # cambiar el futuro no cambia la señal
    assert a[0].entry == b[0].entry and a[0].bar == b[0].bar


def test_orb_retest():
    m1 = _dia([100] * 15 + [100] * 4 + [102] + [101] * 4 + [100.5] + [102] * 4 + [103] + [103] * 30)
    s = orb_signals("d", m1, ORBParams(model="retest", tf=5))
    assert len(s) == 1 and s[0].direction == 1 and s[0].strategy.startswith("ORB con retesteo")


def test_orb_sin_ruptura_no_trade():
    assert orb_signals("d", _dia([100] * 150), ORBParams()) == []


def test_orb_respeta_hora_limite():
    m1 = _dia([100] * 15 + [100] * 200 + [103] * 50)               # ruptura a las 13:05 ET > 12:00
    assert orb_signals("d", m1, ORBParams(last_entry_min=720)) == []
