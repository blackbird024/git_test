from smc_bear.config import required_components
from smc_bear.events import EventTracker
from smc_bear.h4 import H4Analyzer

from helpers import SCENARIO, h4_bars, make_cfg


def run(cfg, rows=SCENARIO, upto=None):
    an = H4Analyzer(cfg)
    bars = h4_bars(rows)
    logs = []
    for b in bars[:upto]:
        logs += an.on_bar(b)
    return an, bars, logs


def test_bos_valid_high_idm_poi():
    an, bars, logs = run(make_cfg(), upto=9)
    assert an.trend == "BEARISH"
    s = an.setup
    assert s.bos_index == 8 and s.bos_level == 97.0
    assert s.created_at == bars[8].close_time
    assert (s.valid_high.price, s.valid_high.index) == (106.0, 4)
    assert (s.idm.price, s.idm.index) == (104.0, 6)
    assert (s.poi.kind, s.poi.low, s.poi.high, s.poi.index) == ("order_block", 102.0, 106.0, 4)
    assert an.status(required_components(make_cfg()))[0] == "READY"


def test_not_bearish_before_bos():
    an, _, _ = run(make_cfg(), upto=8)
    st = an.status(required_components(make_cfg()))
    assert st[0] == "NOT_READY" and st[2] == "H4_NO_BAJISTA"


def test_valid_high_alternatives():
    an, _, _ = run(make_cfg(h4__valid_high__method="last_swing_high_before_bos"), upto=9)
    assert an.setup.valid_high.price == 104.0
    an, _, _ = run(make_cfg(h4__valid_high__method="highest_swing_high_of_leg"), upto=9)
    assert an.setup.valid_high.price == 106.0


def test_fvg_and_premium():
    cfg = make_cfg(h4__poi={"type": "fvg", "fvg_selection": "first_in_leg"})
    an, _, _ = run(cfg, upto=9)
    assert (an.setup.poi.low, an.setup.poi.high) == (99.5, 100.2)
    cfg["h4"]["incentive"] = {"enabled": True, "range_low": "bos_bar_low", "premium_fraction": 0.5,
                              "poi_must_be_in_premium": True, "entry_must_be_in_premium": False}
    an, _, _ = run(cfg, upto=9)
    assert an.setup.premium_price == 101.0
    assert an.setup.poi is None  # FVG 99.5-100.2 no está en premium (>=101)
    st = an.status(required_components(cfg))
    assert st[0] == "NOT_READY" and "poi" in st[1]


def test_missing_required_component_blocks():
    # IDM 'primer swing interno tras el BOS' aún no existe tras la vela 8
    cfg = make_cfg(h4__idm__method="first_internal_swing_high_after_bos")
    an, _, _ = run(cfg, upto=9)
    st = an.status(required_components(cfg))
    assert st[0] == "NOT_READY" and st[1] == ["idm"]


def test_invalidation_close_above_valid_high():
    rows = SCENARIO[:9] + [(96.5, 107.5, 96.0, 107.0)]
    an, _, logs = run(make_cfg(), rows=rows)
    assert an.setup.invalidated_at is not None
    assert any(l["code"] == "H4_SETUP_INVALIDADO" for l in logs)


def test_event_sequence_on_h4_bars():
    cfg = make_cfg(h4__enabling_events__timeframe="H4", h4__enabling_events__sweep_mode="wick_above_close_below")
    an, bars, _ = run(cfg, upto=9)
    s = an.setup
    tr = EventTracker(cfg["h4"]["enabling_events"], s.id, s.ready_since(required_components(cfg)))
    assert tr.check(bars[8], "H4", s) is None           # vela del BOS: anterior a ready_since
    assert tr.check(bars[9], "H4", s) is None           # no barre 104
    e1 = tr.check(bars[10], "H4", s)                    # high 104.3 > 104, close 103 < 104
    assert e1["type"] == "idm_sweep"
    assert not tr.complete
    e2 = tr.check(bars[11], "H4", s)
    assert e2["type"] == "poi_touch" and tr.complete
