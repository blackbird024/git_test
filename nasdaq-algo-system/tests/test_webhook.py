import json
import time

from src.live.webhook import Live5m, Receiver
from src.risk.manager import RiskLimits, RiskManager


def bar(end, c, ub=20100.0, lb=19900.0, media=20000.0, chk=False, h=None, l=None, t=None):
    return {"s": "k", "type": "bar", "t": t if t is not None else int(time.time() * 1000), "end": end, "o": c,
            "h": h if h is not None else c + 2, "l": l if l is not None else c - 2, "c": c, "v": 100,
            "ub": ub, "lb": lb, "media": media, "chk": chk, "lim": 780, "fin": 955}


def rx(tmp_path, enviados):
    return Receiver(Live5m(RiskManager(RiskLimits(risk_per_trade_pct=1.0), 50_000)), "k", db=tmp_path / "j.sqlite", sender=enviados.append)


def test_clave_obligatoria(tmp_path):
    r = rx(tmp_path, [])
    assert r.handle(json.dumps({**bar(600, 20000), "s": "mala"}))[0] == 403
    assert r.handle("texto suelto")[0] == 400


def test_senal_una_vez_y_objetivo(tmp_path):
    env = []; r = rx(tmp_path, env)
    assert r.handle(json.dumps(bar(600, 20150, chk=True)))[0] == 200            # cierre sobre la banda → LARGO
    assert r.eng.pos == 1 and len(env) == 1 and "LONG" in env[0]
    r.handle(json.dumps(bar(605, 20200, h=20260)))                               # toca el objetivo (+100)
    assert r.eng.pos == 0 and any("TP" in e for e in env)


def test_sin_entradas_despues_de_la_hora_limite(tmp_path):
    env = []; r = rx(tmp_path, env)
    r.handle(json.dumps(bar(810, 20150, chk=True)))
    assert r.eng.pos == 0 and env == []


def test_velas_viejas_no_van_a_telegram(tmp_path):
    env = []; r = rx(tmp_path, env)
    r.handle(json.dumps(bar(600, 20150, chk=True, t=int((time.time() - 3600) * 1000))))
    assert r.eng.pos == 1 and env == []                                           # se procesa, pero no se envía


def test_feed_desconectado(tmp_path):
    from datetime import datetime
    from zoneinfo import ZoneInfo
    env = []; r = rx(tmp_path, env); r.last_rx -= 20 * 60
    assert r.watchdog(datetime(2027, 1, 5, 11, 0, tzinfo=ZoneInfo("America/New_York")))
    assert not r.watchdog(datetime(2027, 1, 5, 11, 1, tzinfo=ZoneInfo("America/New_York")))   # una vez por día
