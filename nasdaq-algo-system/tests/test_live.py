import numpy as np
import pytest

from src.execution.broker_adapter import BrokerAdapter
from src.journal import alert_once, conn
from src.risk.manager import RiskLimits, RiskManager
from src.signals.live import LiveNoiseEngine


def test_broker_bloqueado():
    with pytest.raises(PermissionError):
        BrokerAdapter().place_order("MNQ", 1)


def test_alerta_una_sola_vez(tmp_path):
    c = conn(tmp_path / "j.sqlite"); enviados = []
    assert alert_once(c, "k1", "t", "hola", enviados.append)
    assert not alert_once(c, "k1", "t", "hola", enviados.append) and enviados == ["hola"]


def test_motor_en_vivo_entra_y_cierra():
    hist = [np.full(78, 0.001)] * 14                    # banda estrecha: ±0,1 % aprox.
    rm = RiskManager(RiskLimits(risk_per_trade_pct=1.0), 50_000)
    e = LiveNoiseEngine(hist, 20000.0, rm); e.start_session(np.datetime64("2026-01-05"))
    import pandas as pd
    e.s.session = pd.Timestamp("2026-01-05")
    eventos = []
    for i in range(390):
        p = 20000 + (60 if i >= 20 else 0)              # rompe la banda antes de la revisión de las 10:00
        eventos += e.on_bar(p, p + 1, p - 1, p, 10)
    tipos = [x["tipo"] for x in eventos]
    assert "SEÑAL" in tipos and "CIERRE_OPERACION" in tipos
    sen = [x for x in eventos if x["tipo"] == "SEÑAL"][0]["senal"]
    assert sen.direction == "LONG" and sen.timestamp_ny.endswith("10:00") and sen.contracts >= 1


def test_reproduccion_nunca_envia(monkeypatch, tmp_path):
    import src.notifications.telegram as tg
    import urllib.request
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "x"); monkeypatch.setenv("TELEGRAM_CHAT_ID", "y")
    llamadas = []
    monkeypatch.setattr(urllib.request, "urlopen", lambda *a, **k: llamadas.append(1))
    monkeypatch.setattr(tg, "LOG", tmp_path / "a.log")
    import inspect
    from src.execution import paper_trading
    assert "dry_run=True" in inspect.getsource(paper_trading.replay)
    tg.send("prueba", dry_run=True)
    assert llamadas == []
