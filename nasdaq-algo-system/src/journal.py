"""Diario en SQLite: señales, operaciones y alertas enviadas. Cada fila lleva el MODO para no mezclar nunca
BACKTEST, PAPEL, EN_VIVO (datos en tiempo real) y REAL (operaciones ejecutadas en el bróker)."""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

MODOS = ("BACKTEST", "PAPEL", "EN_VIVO", "REAL")
DB = Path(__file__).resolve().parents[1] / "data" / "journal.sqlite"


def conn(path: Path = DB) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(path, check_same_thread=False)   # el receptor usa hilos; las escrituras van con un candado
    c.executescript("""
    CREATE TABLE IF NOT EXISTS senales (id TEXT PRIMARY KEY, modo TEXT, ts_ny TEXT, json TEXT);
    CREATE TABLE IF NOT EXISTS operaciones (id INTEGER PRIMARY KEY AUTOINCREMENT, modo TEXT, sesion TEXT, ts_in TEXT,
        ts_out TEXT, direccion INTEGER, contratos INTEGER, entrada REAL, salida REAL, motivo TEXT, pnl REAL, estrategia TEXT);
    CREATE TABLE IF NOT EXISTS alertas (clave TEXT PRIMARY KEY, ts TEXT, texto TEXT);
    """)
    return c


def save_signal(c, sid: str, modo: str, ts: str, d: dict):
    assert modo in MODOS
    c.execute("INSERT OR IGNORE INTO senales VALUES (?,?,?,?)", (sid, modo, ts, json.dumps(d, ensure_ascii=False))); c.commit()


def save_trade(c, modo: str, **k):
    assert modo in MODOS
    c.execute("INSERT INTO operaciones (modo, sesion, ts_in, ts_out, direccion, contratos, entrada, salida, motivo, pnl, estrategia)"
              " VALUES (?,?,?,?,?,?,?,?,?,?,?)", (modo, k["sesion"], k["ts_in"], k["ts_out"], k["direccion"], k["contratos"],
                                                   k["entrada"], k["salida"], k["motivo"], k["pnl"], k["estrategia"])); c.commit()


def alert_once(c, clave: str, ts: str, texto: str, sender) -> bool:
    """Envía la alerta solo si esa clave no se envió antes (una vez por señal/evento)."""
    if c.execute("SELECT 1 FROM alertas WHERE clave=?", (clave,)).fetchone():
        return False
    sender(texto)
    c.execute("INSERT INTO alertas VALUES (?,?,?)", (clave, ts, texto)); c.commit()
    return True
