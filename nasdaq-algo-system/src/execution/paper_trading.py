"""Papel: alimenta el motor incremental vela a vela y guarda señales/operaciones en el diario con su MODO.
- replay(): reproducción de sesiones históricas → modo «PAPEL» con etiqueta de reproducción (no es en vivo).
- Para papel en tiempo real hace falta una fuente de velas de 1 min en vivo (Databento live, Tradovate, IB o un
  webhook de TradingView por vela). No hay ninguna configurada: ver research/reports/fase11_12.md."""
from __future__ import annotations

import numpy as np

from src.journal import alert_once, conn, save_signal, save_trade
from src.notifications.telegram import send
from src.risk.manager import RiskManager
from src.signals.live import LiveNoiseEngine


def warmup(days: dict, until, lookback: int = 14):
    hist, pc = [], None
    for d in sorted(days):
        if d >= until:
            break
        m = days[d]["m"]
        if days[d]["n"] == 390 and not np.isnan(m[:, 3]).any():
            hist.append(np.abs(m.reshape(78, 5, 5)[:, -1, 3] / m[0, 0] - 1))
        last = m[~np.isnan(m[:, 3])]
        if len(last):
            pc = last[-1, 3]
    return hist[-60:], pc


def replay(days: dict, sessions: list, risk: RiskManager, quality=None, modo="PAPEL", alerts=True, db=None):
    """Las reproducciones históricas NUNCA envían a Telegram: las alertas van solo al registro (modo simulado)."""
    sender = lambda texto: send(texto, dry_run=True)
    hist, pc = warmup(days, sessions[0])
    eng = LiveNoiseEngine(hist, pc, risk, quality=quality)
    c = conn(db) if db else conn()
    for d in sessions:
        x = days[d]; m = x["m"]
        if x["n"] != 390 or np.isnan(m[:, 3]).any():
            continue
        eng.start_session(d)
        for row in m:
            for ev in eng.on_bar(*row):
                if ev["tipo"] == "SEÑAL":
                    save_signal(c, ev["id"], modo, ev["ts"], ev["senal"].to_dict())
                    if alerts:
                        alert_once(c, f"senal-{ev['id']}", ev["ts"], f"[{modo} · reproducción histórica]\n" + ev["senal"].alert_text(), sender)
                elif ev["tipo"] == "CIERRE_OPERACION":
                    save_trade(c, modo, sesion=str(d.date()), ts_in=ev["ts_in"], ts_out=ev["ts"], direccion=ev["direccion"],
                               contratos=ev["contratos"], entrada=ev["entrada"], salida=ev["salida"], motivo=ev["motivo"],
                               pnl=ev["pnl"], estrategia="NOISE BAND MOMENTUM")
                    if alerts and ev.get("aviso"):
                        alert_once(c, f"aviso-{d.date()}-{ev['aviso']}", ev["ts"], f"[{modo}] Trading desactivado: {ev['aviso']}", sender)
                elif ev["tipo"] in ("INVALIDADA", "TRADING_DESACTIVADO") and alerts:
                    alert_once(c, f"{ev['tipo']}-{ev.get('id', d.date())}", ev["ts"], f"[{modo}] {ev['tipo']}: {ev['texto']}", sender)
        eng.end_session()
    return eng
