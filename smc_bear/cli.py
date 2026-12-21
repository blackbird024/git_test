"""Interfaz de línea de comandos.

    python -m smc_bear validate  --config CONFIG
    python -m smc_bear backtest  --config CONFIG --m15 M15.csv [--h4 H4.csv] --out DIR
    python -m smc_bear paper     --config CONFIG --m15 M15.csv [--h4 H4.csv] --out DIR [--follow]
    python -m smc_bear sample-data --out FICHERO.csv --bars N --seed S
"""
from __future__ import annotations

import argparse
import json
import sys

from .config import ConfigError, load_config, validate
from .runner import load_inputs, run_backtest, run_paper
from .sample import synthetic_m15, write_csv


def _cfg_or_exit(path: str) -> dict:
    cfg = load_config(path)
    issues = validate(cfg)
    if issues:
        print(f"Configuración {path}: {len(issues)} parámetro(s) pendiente(s) o inválido(s). "
              "El motor no se ejecuta sin definirlos:", file=sys.stderr)
        for i in issues:
            print(f"  - {i}", file=sys.stderr)
        raise SystemExit(2)
    return cfg


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="smc_bear", description="Estrategia SMC bajista H4/M15 (solo simulación)")
    sub = p.add_subparsers(dest="cmd", required=True)

    v = sub.add_parser("validate", help="Lista los parámetros pendientes de definir")
    v.add_argument("--config", required=True)

    for name in ("backtest", "paper"):
        b = sub.add_parser(name)
        b.add_argument("--config", required=True)
        b.add_argument("--m15", required=True)
        b.add_argument("--h4")
        b.add_argument("--out", required=True)
        if name == "backtest":
            b.add_argument("--console-alerts", action="store_true")
        else:
            b.add_argument("--follow", action="store_true", help="Esperar nuevas filas en el CSV")
            b.add_argument("--poll-seconds", type=float, default=60.0)
            b.add_argument("--replay-delay", type=float, default=0.0)

    s = sub.add_parser("sample-data", help="Genera datos M15 sintéticos")
    s.add_argument("--out", required=True)
    s.add_argument("--bars", type=int, required=True)
    s.add_argument("--seed", type=int, required=True)

    a = p.parse_args(argv)
    if a.cmd == "validate":
        issues = validate(load_config(a.config))
        if not issues:
            print("Configuración completa.")
            return 0
        print(f"{len(issues)} parámetro(s) pendiente(s) o inválido(s):")
        for i in issues:
            print(f"  - {i}")
        return 2
    if a.cmd == "sample-data":
        write_csv(synthetic_m15(a.bars, a.seed), a.out)
        print(f"Escrito {a.out} ({a.bars} velas M15 SINTÉTICAS)")
        return 0
    cfg = _cfg_or_exit(a.config)
    try:
        if a.cmd == "backtest":
            m15, h4 = load_inputs(cfg, a.m15, a.h4)
            res = run_backtest(cfg, m15, h4, a.out, console_alerts=a.console_alerts)
            print(json.dumps(res.summary, indent=2, ensure_ascii=False))
            if res.violations:
                print("VIOLACIONES DE INVARIANTES:", *res.violations, sep="\n  - ", file=sys.stderr)
                return 1
            print(f"Resultados en {a.out}/ (report.md, trades.csv, entries.jsonl, discards.jsonl, signals.jsonl, ...)")
            return 0
        res = run_paper(cfg, a.m15, a.h4, a.out, a.follow, a.poll_seconds, a.replay_delay)
        print(json.dumps(res.summary, indent=2, ensure_ascii=False))
        return 0
    except ConfigError as exc:
        print(exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
