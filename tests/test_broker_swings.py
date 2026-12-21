from datetime import timedelta

import pytest

from smc_bear.broker import SimBroker
from smc_bear.swings import SwingDetector

from helpers import M15, T0, h4_bars, make_cfg
from smc_bear.models import Candle


def m15(rows):
    return [Candle(T0 + i * M15, T0 + (i + 1) * M15, *r) for i, r in enumerate(rows)]


def test_swing_confirmed_only_after_right_bars():
    sd = SwingDetector(1, 2, "strict")
    bars = h4_bars([(1, 2, 0.5, 1.5), (1.5, 5, 1, 4), (4, 4.5, 3, 3.5), (3.5, 4, 2, 2.5)])
    assert sd.update(bars[0]) == [] and sd.update(bars[1]) == [] and sd.update(bars[2]) == []
    out = sd.update(bars[3])
    assert out[0].kind == "high" and out[0].price == 5 and out[0].confirmed_at == bars[3].close_time


def _signal(sl_ref):
    return {"signal_id": 1, "setup_id": 1, "direction": "SHORT", "time": T0.isoformat(),
            "h4_trend": "BEARISH", "h4_status": "READY", "event_time": T0.isoformat(),
            "confirmation": {"time": T0.isoformat()},
            "entry": {"type": "market_next_open"},
            "refs": {"m15_leg_high": sl_ref, "h4_valid_high": None, "h4_poi_high": None, "h4_range_low": 90}}


def test_broker_rejects_long():
    b = SimBroker(make_cfg())
    sig = _signal(101)
    sig["direction"] = "LONG"
    with pytest.raises(ValueError):
        b.submit(sig, T0)


@pytest.mark.parametrize("policy,reason", [("sl_first", "SL"), ("tp_first", "TP")])
def test_same_bar_policy(policy, reason):
    cfg = make_cfg(execution__same_bar_sl_tp_policy=policy)
    b = SimBroker(cfg)
    b.submit(_signal(101), T0)
    bars = m15([(100, 100.2, 99.9, 100), (100, 101.5, 97.0, 99)])  # entrada 100, SL 101, TP 98
    b.on_bar(bars[0])
    assert b.open and b.open[0].sl == 101 and b.open[0].tp == 98
    b.on_bar(bars[1])
    assert b.closed[0].exit_reason == reason


def test_gap_through_stop_and_costs():
    cfg = make_cfg(costs__spread=0.1, costs__slippage=0.05, costs__commission_per_unit_per_side=0.01)
    b = SimBroker(cfg)
    b.submit(_signal(101), T0)
    bars = m15([(100, 100.2, 99.9, 100), (102, 102.5, 101.8, 102.2)])
    b.on_bar(bars[0])
    tr = b.open[0]
    assert tr.entry == pytest.approx(100 - 0.05)
    b.on_bar(bars[1])
    tr = b.closed[0]
    assert tr.exit_reason == "SL_GAP" and tr.exit == pytest.approx(102 + 0.1 + 0.05)
    assert tr.pnl == pytest.approx((tr.entry - tr.exit) * tr.qty - 0.01 * tr.qty * 2)
    assert tr.r_multiple < -1  # el gap + costes empeoran la pérdida por encima de 1R


def test_risk_sizing_percent():
    b = SimBroker(make_cfg())
    b.submit(_signal(102), T0)
    b.on_bar(m15([(100, 100.1, 99.95, 100)])[0])
    tr = b.open[0]
    assert tr.risk_cash == pytest.approx(100.0)  # 1% de 10000 (valor de prueba)
    assert tr.qty == pytest.approx(50.0)
