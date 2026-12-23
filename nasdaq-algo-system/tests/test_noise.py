import numpy as np

from src.strategies.noise_band import NoiseParams, bands, checkpoint_minutes, decide, sigma_curve


def test_sigma_tod_es_media_de_sesiones_previas():
    h = np.array([[0.01, 0.02], [0.03, 0.04]])
    assert np.allclose(sigma_curve("tod", h, None, None, 2), [0.02, 0.03])


def test_sigma_crece_con_el_tiempo_atr_rv():
    s = sigma_curve("atr", None, 0.02, None)
    assert s[-1] == 0.02 and s[0] < s[100] < s[-1]


def test_bandas_ancla_hueco():
    up, dn = bands(100.0, 98.0, np.array([0.01]), 1.0)
    assert up[0] == 101.0 and dn[0] == 98.0 * 0.99


def test_revisiones_cada_30():
    cp = checkpoint_minutes(NoiseParams())
    assert cp[0] == 29 and cp[-1] == 359 and len(cp) == 12


def test_decision_entrada_y_salida():
    p = NoiseParams()
    assert decide(29, 0, 105, 104, 96, 100, p) == ("enter", 1)
    assert decide(59, 1, 103.9, 104, 96, 100, p) == ("exit", None)
    assert decide(59, 0, 100, 104, 96, 100, p) == (None, None)


def test_no_perseguir_y_volatilidad_minima():
    p = NoiseParams(max_ext=0.5, min_vol_pct=20)
    assert decide(29, 0, 110, 104, 96, 100, p) == (None, None)          # demasiado lejos de la banda
    assert decide(29, 0, 105, 104, 96, 100, p, sig_close_pct=10) == (None, None)
    assert decide(29, 0, 105, 104, 96, 100, p, sig_close_pct=50) == ("enter", 1)


def test_ultima_entrada():
    assert decide(359, 0, 105, 104, 96, 100, NoiseParams(last_entry=780)) == (None, None)
