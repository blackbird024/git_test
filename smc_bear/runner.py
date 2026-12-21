"""Modos de ejecución: backtest y paper trading (simulado). Ninguno envía órdenes reales."""
from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass

from .broker import SimBroker
from .config import get, validate_or_raise
from .data import H4, M15, data_quality, load_csv, parse_ts, resample_h4
from .engine import SignalEngine
from .journal import Alerts, Journal
from .models import Candle
from .report import summarize, to_markdown
from .verify import verify_run


@dataclass
class RunResult:
    summary: dict
    violations: list[str]
    journal: Journal
    trades: list[dict]
    engine: SignalEngine


def _h4_bars_for_verify(cfg: dict, m15: list[Candle], h4: list[Candle] | None) -> list[Candle]:
    if get(cfg, "data.h4_source") == "resample":
        return resample_h4(m15, get(cfg, "data.h4_resample_offset_minutes"))
    return h4 or []


def run_backtest(cfg: dict, m15: list[Candle], h4: list[Candle] | None = None, out_dir: str | None = None,
                 console_alerts: bool = False) -> RunResult:
    validate_or_raise(cfg)
    journal = Journal(out_dir)
    alerts = Alerts(console=console_alerts, file_path=os.path.join(out_dir, "alerts.jsonl") if out_dir else None)
    broker = SimBroker(cfg)
    eng = SignalEngine(cfg, h4_bars=h4, journal=journal, alerts=alerts, broker=broker,
                       signal_log_mode=get(cfg, "logging.signal_log_mode", "changes"))
    for b in m15:
        eng.on_m15_bar(b)
    eng.finalize()
    trades = [t.to_dict() for t in broker.closed]
    journal.write_trades(trades)
    violations = verify_run(cfg, journal.records["entries"], trades, _h4_bars_for_verify(cfg, m15, h4))
    summary = summarize(trades, journal.records["discards"], float(get(cfg, "risk.initial_equity")),
                        journal.records["entries"])
    summary["invariant_violations"] = len(violations)
    if out_dir:
        with open(os.path.join(out_dir, "summary.json"), "w", encoding="utf-8") as fh:
            json.dump(summary, fh, indent=2, ensure_ascii=False)
        q = {"m15": data_quality(m15, M15)}
        if h4:
            q["h4"] = data_quality(h4, H4)
        with open(os.path.join(out_dir, "report.md"), "w", encoding="utf-8") as fh:
            fh.write(to_markdown(summary, violations, q, []))
    journal.close()
    alerts.close()
    return RunResult(summary, violations, journal, trades, eng)


def run_paper(cfg: dict, m15_path: str, h4_path: str | None, out_dir: str, follow: bool,
              poll_seconds: float, replay_delay: float, max_polls: int | None = None) -> RunResult:
    """Paper trading: procesa el CSV vela a vela y, con ``follow``, espera nuevas
    filas añadidas al fichero (p. ej. por un proceso externo de descarga).
    Todas las órdenes se simulan con SimBroker."""
    validate_or_raise(cfg)
    ts_ref = get(cfg, "data.timestamp_refers_to")
    h4 = load_csv(h4_path, H4, ts_ref) if get(cfg, "data.h4_source") == "file" else None
    journal = Journal(out_dir)
    alerts = Alerts(console=True, file_path=os.path.join(out_dir, "alerts.jsonl"))
    broker = SimBroker(cfg)
    eng = SignalEngine(cfg, h4_bars=h4, journal=journal, alerts=alerts, broker=broker,
                       signal_log_mode=get(cfg, "logging.signal_log_mode", "changes"))
    print("[PAPER] Modo simulado: no se envía ninguna orden real.", flush=True)
    processed = 0
    polls = 0
    last_state = None
    while True:
        bars = load_csv(m15_path, M15, ts_ref)
        for b in bars[processed:]:
            last_state = eng.on_m15_bar(b)
            processed += 1
            if replay_delay > 0:
                time.sleep(replay_delay)
        if last_state is not None:
            print(f"[PAPER] {last_state.time} H4={last_state.h4_status}/{last_state.h4_trend} "
                  f"M15={last_state.m15_status} motivo={last_state.reason_code}: {last_state.reason}", flush=True)
        if not follow:
            break
        polls += 1
        if max_polls is not None and polls >= max_polls:
            break
        time.sleep(poll_seconds)
    trades = [t.to_dict() for t in broker.closed]  # las abiertas siguen abiertas en paper
    journal.write_trades(trades)
    with open(os.path.join(out_dir, "open_positions.json"), "w", encoding="utf-8") as fh:
        json.dump([{"trade_id": t.trade_id, "entry": t.entry, "sl": t.sl, "tp": t.tp, "qty": t.qty}
                   for t in broker.open], fh, indent=2)
    summary = summarize(trades, journal.records["discards"], float(get(cfg, "risk.initial_equity")),
                        journal.records["entries"])
    journal.close()
    alerts.close()
    return RunResult(summary, [], journal, trades, eng)


def load_inputs(cfg: dict, m15_path: str, h4_path: str | None) -> tuple[list[Candle], list[Candle] | None]:
    ts_ref = get(cfg, "data.timestamp_refers_to")
    m15 = load_csv(m15_path, M15, ts_ref)
    h4 = None
    if get(cfg, "data.h4_source") == "file":
        if not h4_path:
            raise SystemExit("data.h4_source='file' requiere --h4")
        h4 = load_csv(h4_path, H4, ts_ref)
    return m15, h4


__all__ = ["run_backtest", "run_paper", "load_inputs", "RunResult", "parse_ts"]
