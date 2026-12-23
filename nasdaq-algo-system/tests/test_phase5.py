import numpy as np

from src.regime.classifier import RegimeParams, classify, realized_vol
from src.strategies.vwap import VWAPParams, reversion_signal, trend_filter, vwap_context


def test_vwap_aceptacion_y_recuperacion():
    c = np.array([10, 9, 9, 9, 11, 11, 11, 11.0]); v = np.ones(8)
    ctx = vwap_context(c, c, c, v, VWAPParams(accept_n=3, slope_n=2))
    assert ctx["accept"][3] == -1 and ctx["reclaim"][4] == 1 and ctx["accept"][7] == 1


def test_vwap_causal():
    rng = np.random.default_rng(1); x = 100 + rng.normal(size=80).cumsum(); v = np.ones(80)
    a = vwap_context(x, x, x, v); b = vwap_context(x[:50], x[:50], x[:50], v[:50])
    for k in ("vwap", "accept", "reclaim", "reject"):
        assert np.allclose(a[k][:50], b[k])


def test_reversion_y_tendencia():
    ctx = {"dist_sd": np.array([-2.5, 0.0, 2.5]), "accept": np.array([1, 1, -1]), "slope": np.array([0.1, -0.1, -0.1])}
    assert [reversion_signal(ctx, k) for k in range(3)] == [1, 0, -1]
    assert trend_filter(ctx, 0, 1) and not trend_filter(ctx, 1, 1) and trend_filter(ctx, 2, -1)


def test_clasificador_tendencia_y_shock():
    n = 30; c = np.linspace(100, 110, n)
    out = classify(c, np.full(n, 30.0), c + 1, c, c - 1, np.full(n, 0.1), np.full(n, 0.001),
                   np.full(n, 0.001), np.ones(n), np.full((25, n), 0.001), np.full(n, 0.001))
    assert out["direccion"][10] == "TENDENCIA_ALCISTA"
    ra = np.full(n, 0.001); ra[12] = 0.01
    out = classify(c, np.full(n, 30.0), c + 1, c, c - 1, np.full(n, 0.1), np.full(n, 0.001), ra, np.ones(n),
                   np.full((25, n), 0.001), np.full(n, 0.001), RegimeParams(shock_cooldown=3))
    assert out["inestable"][12] and out["inestable"][14] and not out["inestable"][16] and out["no_trade"][13]


def test_clasificador_causal():
    rng = np.random.default_rng(2); n = 40; c = 100 + rng.normal(size=n).cumsum()
    args = lambda m: (c[:m], np.full(m, 25.0), c[:m] + 0.5, c[:m], c[:m] - 0.2, np.full(m, 0.05),
                      realized_vol(c[:m], 6), np.abs(np.r_[0, np.diff(c[:m])]) / 100, np.ones(m),
                      np.full((25, m), 0.002), np.full(m, 0.002))
    a = classify(*args(40)); b = classify(*args(25))
    assert (a["direccion"][:25] == b["direccion"]).all() and (a["volatilidad"][:25] == b["volatilidad"]).all()
