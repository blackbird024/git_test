"""Pruebas históricas (sobre series sintéticas) de los invariantes clave:

* M15 nunca genera una entrada antes del evento habilitante H4.
* Todas las entradas son cortas y con H4 bajista y listo (recalculado de forma independiente).
* Sin sesgo de anticipación: truncar los datos no cambia las señales previas.
"""
from datetime import datetime

import pytest

from smc_bear.runner import run_backtest
from smc_bear.sample import synthetic_m15

from helpers import make_cfg

VARIANTS = {
    "base_m15_event": {},
    "h4_event": {"h4__enabling_events__timeframe": "H4"},
    "poi_only_wick": {"h4__enabling_events__sequence": ["poi_touch"], "h4__required_components": ["valid_high", "poi"],
                      "m15__confirmation__break_source": "wick"},
    "mitigation_after_event_swing": {
        "h4__enabling_events__sequence": ["poi_mitigation"], "h4__enabling_events__mitigation_mode": "penetration_fraction",
        "h4__enabling_events__mitigation_fraction": 0.5, "h4__required_components": ["valid_high", "poi"],
        "m15__confirmation__reference_swing": "swing_low_formed_after_event",
        "execution__one_signal_per_setup": False, "execution__after_window_expiry": "rearm_events",
        "execution__max_open_trades": 3},
    "premium_limit": {
        "h4__incentive": {"enabled": True, "range_low": "lowest_low_since_bos", "premium_fraction": 0.5,
                          "poi_must_be_in_premium": False, "entry_must_be_in_premium": True},
        "h4__required_components": ["valid_high", "idm", "poi", "premium_zone"],
        "m15__entry": {"type": "limit_at_zone", "zone_type": "fvg", "zone_level": "midpoint", "expiry_bars": 16},
        "m15__leg_high": "last_swing_high_before_break",
        "risk__take_profit": {"type": "h4_range_low", "value": None}},
}


@pytest.mark.parametrize("variant", sorted(VARIANTS))
@pytest.mark.parametrize("seed", [1, 2, 3, 4, 5])
def test_invariants_random_series(variant, seed):
    cfg = make_cfg(**VARIANTS[variant])
    m15 = synthetic_m15(12000, seed)
    res = run_backtest(cfg, m15)
    assert res.violations == [], res.violations
    for sig in res.journal.records["entries"]:
        ev = datetime.fromisoformat(sig["event_time"])
        assert datetime.fromisoformat(sig["confirmation"]["bar_open_time"]) >= ev
        assert sig["direction"] == "SHORT"
    for tr in res.trades:
        assert tr["direction"] == "SHORT"
        assert datetime.fromisoformat(tr["fill_bar_open"]) >= datetime.fromisoformat(tr["event_time"])


@pytest.mark.parametrize("variant", sorted(VARIANTS))
def test_invariants_exercise_some_entries(variant):
    total = 0
    for seed in range(1, 6):
        total += len(run_backtest(make_cfg(**VARIANTS[variant]), synthetic_m15(12000, seed)).journal.records["entries"])
    assert total > 0, "las pruebas de invariantes deben ejercitar entradas reales"


@pytest.mark.parametrize("seed", [11, 12])
def test_no_lookahead_truncation(seed):
    cfg = make_cfg()
    m15 = synthetic_m15(10000, seed)
    full = run_backtest(cfg, m15).journal.records
    cut = 6000
    part = run_backtest(cfg, m15[:cut]).journal.records
    cut_t = m15[cut - 1].close_time.isoformat()
    a = [(e["signal_id"], e["time"], e["event_time"]) for e in full["entries"] if e["time"] <= cut_t]
    b = [(e["signal_id"], e["time"], e["event_time"]) for e in part["entries"]]
    assert a == b
    ha = [(r["time"], r["code"]) for r in full["h4"] if r["time"] <= cut_t]
    hb = [(r["time"], r["code"]) for r in part["h4"]]
    assert ha == hb
