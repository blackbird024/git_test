"""Registro de señales, eventos, descartes, órdenes y operaciones + alertas."""
from __future__ import annotations

import csv
import json
import os
import sys
from typing import Any


def _clean(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {k: _clean(v) for k, v in obj.items() if not str(k).startswith("_")}
    if isinstance(obj, list):
        return [_clean(v) for v in obj]
    if hasattr(obj, "isoformat"):
        return obj.isoformat()
    return obj


class Journal:
    """Guarda en memoria y, si hay ``out_dir``, en ficheros JSONL.

    Ficheros: h4.jsonl, signals.jsonl (estado por vela o por cambio), events.jsonl,
    entries.jsonl, discards.jsonl, orders.jsonl, trades.csv (al finalizar).
    """

    KINDS = ("h4", "signals", "events", "entries", "discards", "orders")

    def __init__(self, out_dir: str | None = None):
        self.out_dir = out_dir
        self.records: dict[str, list[dict]] = {k: [] for k in self.KINDS}
        self._fh = {}
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)
            for k in self.KINDS:
                self._fh[k] = open(os.path.join(out_dir, f"{k}.jsonl"), "w", encoding="utf-8")

    def write(self, kind: str, rec: dict) -> None:
        rec = _clean(rec)
        self.records[kind].append(rec)
        fh = self._fh.get(kind)
        if fh:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            fh.flush()

    def write_trades(self, trades: list[dict]) -> None:
        if not self.out_dir:
            return
        path = os.path.join(self.out_dir, "trades.csv")
        cols = list(trades[0].keys()) if trades else ["trade_id"]
        with open(path, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=cols)
            w.writeheader()
            for t in trades:
                w.writerow(t)

    def close(self) -> None:
        for fh in self._fh.values():
            fh.close()
        self._fh = {}


class Alerts:
    """Alertas locales (consola y/o fichero). No envían nada a terceros."""

    def __init__(self, console: bool = False, file_path: str | None = None):
        self.console = console
        self.fh = open(file_path, "w", encoding="utf-8") if file_path else None
        self.sent: list[dict] = []

    def emit(self, kind: str, time: str, message: str, payload: dict | None = None) -> None:
        rec = {"kind": kind, "time": time, "message": message, "payload": _clean(payload or {})}
        self.sent.append(rec)
        line = f"[ALERTA {kind}] {time} | {message}"
        if self.console:
            print(line, file=sys.stdout, flush=True)
        if self.fh:
            self.fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            self.fh.flush()

    def close(self) -> None:
        if self.fh:
            self.fh.close()
            self.fh = None
