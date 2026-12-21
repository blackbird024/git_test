"""Verificación independiente de invariantes sobre los resultados de una ejecución.

Invariantes comprobados para cada señal de entrada y operación simulada:
  1. Dirección SHORT (nunca largos).
  2. Existe un evento habilitante y la vela de confirmación M15 abre en o
     después del instante del evento (cierre de la vela del evento).
  3. La ejecución simulada ocurre en una vela que abre en o después de la señal.
  4. Recalculando H4 desde cero con solo las velas H4 cerradas hasta el instante
     de la señal, la tendencia es BEARISH, el setup coincide, no está invalidado
     y tiene todos los componentes obligatorios.
"""
from __future__ import annotations

from datetime import datetime

from .config import required_components
from .h4 import H4Analyzer
from .models import Candle


def _t(s: str | None) -> datetime | None:
    return datetime.fromisoformat(s) if s else None


def verify_run(cfg: dict, entries: list[dict], trades: list[dict], h4_bars: list[Candle]) -> list[str]:
    v: list[str] = []
    req = required_components(cfg)

    for sig in entries:
        sid = sig["signal_id"]
        if sig.get("direction") != "SHORT":
            v.append(f"señal {sid}: dirección {sig.get('direction')} != SHORT")
        ev_t = _t(sig.get("event_time"))
        conf = sig.get("confirmation") or {}
        conf_open = _t(conf.get("bar_open_time"))
        sig_t = _t(sig.get("time"))
        if ev_t is None or not sig.get("events"):
            v.append(f"señal {sid}: sin evento habilitante")
        elif conf_open is None or conf_open < ev_t:
            v.append(f"señal {sid}: confirmación M15 ({conf_open}) antes del evento H4 ({ev_t})")
        for e in sig.get("events", []):
            if _t(e["time"]) > sig_t:
                v.append(f"señal {sid}: evento posterior a la señal")
        if sig.get("h4_trend") != "BEARISH" or sig.get("h4_status") != "READY":
            v.append(f"señal {sid}: H4 trend={sig.get('h4_trend')} status={sig.get('h4_status')}")

    # recálculo independiente de H4
    an = H4Analyzer(cfg)
    ptr = 0
    for sig in sorted(entries, key=lambda s: s["time"]):
        sig_t = _t(sig["time"])
        while ptr < len(h4_bars) and h4_bars[ptr].close_time <= sig_t:
            an.on_bar(h4_bars[ptr])
            ptr += 1
        s = an.setup
        if an.trend != "BEARISH":
            v.append(f"señal {sig['signal_id']}: recálculo H4 trend={an.trend}")
        if s is None or s.id != sig["setup_id"]:
            v.append(f"señal {sig['signal_id']}: recálculo H4 setup={s.id if s else None} != {sig['setup_id']}")
        elif s.invalidated_at is not None:
            v.append(f"señal {sig['signal_id']}: setup invalidado en recálculo ({s.invalid_reason})")
        else:
            miss = [c for c in req if not s.has(c)]
            if miss:
                v.append(f"señal {sig['signal_id']}: faltan componentes H4 obligatorios {miss}")
        if s is not None and s.created_at > _t(sig["event_time"]):
            v.append(f"señal {sig['signal_id']}: evento anterior a la creación del setup")

    by_sig = {s["signal_id"]: s for s in entries}
    for tr in trades:
        if tr["direction"] != "SHORT":
            v.append(f"trade {tr['trade_id']}: dirección {tr['direction']}")
        fill_open = _t(tr["fill_bar_open"])
        if fill_open < _t(tr["signal_time"]):
            v.append(f"trade {tr['trade_id']}: ejecutado antes de la señal")
        if fill_open < _t(tr["event_time"]):
            v.append(f"trade {tr['trade_id']}: ejecutado antes del evento H4")
        if tr["signal_id"] not in by_sig:
            v.append(f"trade {tr['trade_id']}: sin señal registrada")
        if not (tr["sl"] > tr["entry"] > tr["tp"]):
            v.append(f"trade {tr['trade_id']}: niveles no coherentes con corto (sl>entry>tp)")
    return v
