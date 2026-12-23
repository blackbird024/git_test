import pandas as pd

from src.risk.manager import DDType, PropRules, RiskLimits, RiskManager
from src.signals.generator import build_signal, calibrate_quality


def test_tamano_mnq():
    rm = RiskManager(RiskLimits(risk_per_trade_pct=0.25), equity=50_000)   # 125 $ de riesgo
    assert rm.size(20000, 19975) == 2      # 25 pts × 2 $ + 3,5 $ de costes = 53,5 $ por contrato → 2
    assert rm.size(20000, 20000) == 0      # stop inválido


def test_limites_diarios():
    rm = RiskManager(RiskLimits(max_consecutive_losses=2, max_trades_per_day=3), equity=50_000)
    rm.on_trade_closed(-100); assert rm.can_trade()
    rm.on_trade_closed(-100); assert not rm.can_trade() and "seguidas" in rm.disabled_reason
    rm.end_of_day(); assert rm.can_trade()


def test_perdida_diaria_maxima():
    rm = RiskManager(RiskLimits(max_daily_loss_pct=1.0, max_consecutive_losses=99), equity=50_000)
    rm.on_trade_closed(-501); assert not rm.can_trade()


def test_prop_trailing_eod_y_bloqueo():
    prop = PropRules("Prueba 50K", 50_000, 2_000, DDType.TRAILING_EOD, dd_lock_at=50_000, profit_target=3_000,
                     consistency_max_day_share=0.5)
    rm = RiskManager(RiskLimits(max_consecutive_losses=99, max_trades_per_day=99, max_daily_loss_pct=99), 50_000, prop=prop)
    assert rm.threshold() == 48_000
    rm.on_trade_closed(1_500); assert rm.threshold() == 48_000        # EOD: no sube hasta el cierre del día
    rm.end_of_day(); assert rm.threshold() == 49_500
    rm.on_trade_closed(1_000); rm.end_of_day(); assert rm.threshold() == 50_000   # bloqueado
    rm.on_trade_closed(600); rm.end_of_day()
    st = rm.prop_status(); assert st["objetivo_alcanzado"] and st["consistencia_ok"]
    rm.on_trade_closed(-3_200); assert not rm.can_trade() and "umbral" in rm.disabled_reason


def test_tamano_limitado_por_margen_de_la_prop():
    prop = PropRules("P", 50_000, 2_000, DDType.STATIC)
    rm = RiskManager(RiskLimits(risk_per_trade_pct=10), 48_100, prop=prop)
    assert rm.size(20000, 19950) <= 0       # margen 100 $ < riesgo de 1 contrato (103,5 $)


def test_senal_valida_e_invalida():
    s = build_signal("MNQ", "2026-12-22 10:30", 1, "Banda de ruido", 25450, 25400, 25550, "TENDENCIA_ALCISTA",
                     ["Cierre sobre la banda"], "Cierre de 5 min de vuelta en la zona", 1, 103.5)
    assert s.risk_reward == "1:2.0" and "NASDAQ ALGO SIGNAL" in s.alert_text()
    assert build_signal("MNQ", "t", 1, "x", 100, 101, 110, "R", [], "", 1, 1) is None      # stop al lado equivocado


def test_calidad_desde_fuera_de_muestra():
    t = pd.DataFrame({"regimen": ["A", "A", "B"], "pnl": [10.0, -5.0, 3.0]})
    q = calibrate_quality(t)
    assert "PF 2.00" in q["A"] and q["B"] == "1 ops"
