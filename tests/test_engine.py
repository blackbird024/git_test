from datetime import datetime

import pytest

from smc_bear.config import ConfigError, load_config, validate
from smc_bear.data import resample_h4
from smc_bear.engine import SignalEngine
from smc_bear.runner import run_backtest

from helpers import SCENARIO, h4_bars, h4_to_m15, make_cfg


def scenario_m15():
    return h4_to_m15(h4_bars(SCENARIO))


def test_template_has_no_strategy_defaults():
    issues = validate(load_config("config.example.json"))
    assert len(issues) > 20
    with pytest.raises(ConfigError):
        SignalEngine(load_config("config.example.json"))


def test_incoherent_required_components_rejected():
    cfg = make_cfg(h4__required_components=[])  # el evento idm_sweep necesita idm, poi_touch necesita poi
    issues = validate(cfg)
    assert any("INCOHERENTE h4.required_components" in i for i in issues)


def test_resample_roundtrip():
    h4 = resample_h4(scenario_m15(), 0)
    assert [(b.open, b.high, b.low, b.close) for b in h4] == [pytest.approx(r) for r in SCENARIO]


@pytest.mark.parametrize("tf", ["M15", "H4"])
def test_scenario_produces_short_after_event(tf):
    cfg = make_cfg(h4__enabling_events__timeframe=tf)
    res = run_backtest(cfg, scenario_m15())
    assert res.violations == []
    entries = res.journal.records["entries"]
    assert len(entries) == 1
    sig = entries[0]
    assert sig["direction"] == "SHORT" and sig["h4_trend"] == "BEARISH"
    assert [e["type"] for e in sig["events"]] == ["idm_sweep", "poi_touch"]
    ev = datetime.fromisoformat(sig["event_time"])
    conf_open = datetime.fromisoformat(sig["confirmation"]["bar_open_time"])
    assert conf_open >= ev
    bos_close = h4_bars(SCENARIO)[8].close_time
    assert ev > bos_close
    tr = res.trades[0]
    assert tr["sl"] > tr["entry"] > tr["tp"]
    assert tr["exit_reason"] == "TP"


def test_no_entry_without_enabling_event():
    # tras el BOS el precio nunca vuelve al IDM ni al POI
    rows = SCENARIO[:9] + [(96.5, 97.5, 95.0, 95.5), (95.5, 96.0, 93.0, 93.5), (93.5, 94.5, 92.5, 94.0),
                           (94.0, 94.2, 91.0, 91.5)]
    res = run_backtest(make_cfg(), h4_to_m15(h4_bars(rows)))
    assert res.journal.records["entries"] == []
    codes = {s["reason_code"] for s in res.journal.records["signals"]}
    assert "ESPERANDO_EVENTO_H4" in codes
    assert all(s["m15_status"] in ("DISABLED",) for s in res.journal.records["signals"])


def test_no_entry_when_h4_component_missing():
    cfg = make_cfg(h4__idm__method="first_internal_swing_high_after_bos")
    # sin swing interno tras el BOS en las velas siguientes => IDM nunca disponible
    rows = SCENARIO[:9] + [(96.5, 97.0, 95.0, 95.5), (95.5, 96.0, 93.0, 93.5), (93.5, 94.0, 91.0, 91.5)]
    res = run_backtest(cfg, h4_to_m15(h4_bars(rows)))
    assert res.journal.records["entries"] == []
    assert any(s["reason_code"] == "H4_FALTAN_COMPONENTES" and s["h4_missing"] == ["idm"]
               for s in res.journal.records["signals"])


def test_no_entry_in_bullish_h4():
    rows = [(100 + i, 101.5 + i, 99.5 + i, 101 + i) if i % 3 else (100 + i, 100.5 + i, 98.8 + i, 99.2 + i)
            for i in range(30)]
    res = run_backtest(make_cfg(), h4_to_m15(h4_bars(rows)))
    assert res.journal.records["entries"] == []
    assert all(s["h4_status"] != "READY" for s in res.journal.records["signals"])


def test_state_reports_reason_and_timestamps():
    eng = SignalEngine(make_cfg())
    states = [eng.on_m15_bar(b) for b in scenario_m15()]
    first = states[0]
    assert first.action == "WAIT" and first.m15_status == "DISABLED" and first.reason_code == "H4_NO_BAJISTA"
    sig_states = [s for s in states if s.action == "ENTRY_SIGNAL"]
    assert len(sig_states) == 1
    st = sig_states[0]
    assert st.timestamps["event_time"] is not None and st.timestamps["confirmation_time"] == st.time
    # ninguna vela antes del evento puede estar en SEARCHING
    ev = datetime.fromisoformat(st.signal["event_time"])
    for s in states:
        if s.m15_status == "SEARCHING":
            assert datetime.fromisoformat(s.bar_open_time) >= ev


def test_limit_entry_mode():
    cfg = make_cfg(m15__entry={"type": "limit_at_zone", "zone_type": "order_block", "ob_zone": "high_low",
                               "zone_level": "proximal", "expiry_bars": 8})
    res = run_backtest(cfg, scenario_m15())
    assert res.violations == []
    orders = res.journal.records["orders"]
    assert any(o["kind"] == "order_submitted" and o["type"] == "limit" for o in orders)


def test_verifier_detects_violations():
    """El verificador debe fallar si una entrada precede al evento o no es corta."""
    from smc_bear.verify import verify_run
    cfg = make_cfg()
    res = run_backtest(cfg, scenario_m15())
    sig = dict(res.journal.records["entries"][0])
    bad = dict(sig, direction="LONG", confirmation=dict(sig["confirmation"], bar_open_time="2024-01-01T00:00:00+00:00"))
    v = verify_run(cfg, [bad], [], resample_h4(scenario_m15(), 0))
    assert any("SHORT" in x for x in v) and any("antes del evento" in x for x in v)
    early = dict(sig, time="2024-01-02T08:00:00+00:00")  # antes del BOS H4
    v = verify_run(cfg, [early], [], resample_h4(scenario_m15(), 0))
    assert any("recálculo H4" in x for x in v)


def test_paper_mode_simulated(tmp_path):
    from smc_bear.runner import run_paper
    from smc_bear.sample import write_csv
    path = tmp_path / "m15.csv"
    write_csv(scenario_m15(), str(path))
    res = run_paper(make_cfg(), str(path), None, str(tmp_path / "out"), follow=False,
                    poll_seconds=0, replay_delay=0)
    assert len(res.journal.records["entries"]) == 1
    assert (tmp_path / "out" / "alerts.jsonl").exists()
    assert (tmp_path / "out" / "open_positions.json").exists()


def test_cli_validate_template_fails():
    from smc_bear.cli import main
    assert main(["validate", "--config", "config.example.json"]) == 2
