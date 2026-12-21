"""Seguimiento del/los evento(s) H4 habilitante(s)."""
from __future__ import annotations

from datetime import datetime

from .h4 import H4Setup
from .models import Candle, iso


def check_event(etype: str, bar: Candle, setup: H4Setup, ecfg: dict) -> tuple[bool, float | None]:
    if etype == "idm_sweep":
        lvl = setup.idm.price
        if ecfg["sweep_mode"] == "wick_above":
            return bar.high > lvl, lvl
        return (bar.high > lvl and bar.close < lvl), lvl
    poi = setup.poi
    if etype == "poi_touch":
        return bar.high >= poi.low, poi.low
    if etype == "poi_mitigation":
        if ecfg["mitigation_mode"] == "penetration_fraction":
            lvl = poi.low + ecfg["mitigation_fraction"] * (poi.high - poi.low)
            return bar.high >= lvl, lvl
        return (poi.low <= bar.close <= poi.high), None
    raise ValueError(etype)


class EventTracker:
    """Detecta la secuencia configurada de eventos sobre un setup H4.

    - Solo se evalúan velas cuya apertura es >= ``ready_since`` (cuando el setup
      y sus componentes obligatorios ya se conocían).
    - Cada evento posterior debe ocurrir en una vela que abra en o después del
      cierre de la vela del evento anterior (no se asume orden intravela).
    - La marca de tiempo del evento es el cierre de la vela donde se detecta.
    """

    def __init__(self, ecfg: dict, setup_id: int, ready_since: datetime):
        self.ecfg = ecfg
        self.sequence: list[str] = list(ecfg["sequence"])
        self.timeframe: str = ecfg["timeframe"]
        self.setup_id = setup_id
        self.ready_since = ready_since
        self.done: list[dict] = []

    @property
    def complete(self) -> bool:
        return len(self.done) == len(self.sequence)

    @property
    def next_event(self) -> str | None:
        return None if self.complete else self.sequence[len(self.done)]

    def check(self, bar: Candle, tf: str, setup: H4Setup) -> dict | None:
        if self.complete or tf != self.timeframe or setup.id != self.setup_id:
            return None
        if bar.open_time < self.ready_since:
            return None
        if self.done and bar.open_time < self.done[-1]["_time"]:
            return None
        etype = self.next_event
        hit, lvl = check_event(etype, bar, setup, self.ecfg)
        if not hit:
            return None
        rec = {"type": etype, "timeframe": tf, "level": lvl, "time": iso(bar.close_time),
               "bar_open_time": iso(bar.open_time), "bar_high": bar.high, "bar_close": bar.close,
               "setup_id": setup.id, "_time": bar.close_time, "_bar_open": bar.open_time}
        self.done.append(rec)
        return rec

    def public(self) -> list[dict]:
        return [{k: v for k, v in r.items() if not k.startswith("_")} for r in self.done]
