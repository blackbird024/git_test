"""Motor incremental (papel / en vivo): recibe velas de 1 min una a una y devuelve estado, señales y eventos.
Usa exactamente la lógica validada (banda de ruido σ por hora del día, revisiones cada 30 min, última entrada 13:00
ET, 50/100, salida por banda/media, cierre 15:55) y la gestión de riesgo. No envía órdenes: solo señales."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from src.indicators.core import atr, session_vwap
from src.risk.manager import RiskManager
from src.signals.generator import build_signal
from src.strategies.noise_band import NoiseParams, bands, decide, sigma_curve

ET = "America/New_York"


@dataclass
class LiveState:
    session: object = None
    bars: list = field(default_factory=list)
    pos: int = 0
    entry: float | None = None
    stop: float | None = None
    target: float | None = None
    contracts: int = 0
    ts_in: str | None = None
    signal_id: str | None = None


class LiveNoiseEngine:
    def __init__(self, hist_moves: list, prev_close: float, risk: RiskManager, p: NoiseParams = NoiseParams(last_entry=780),
                 stop_pts=50.0, target_pts=100.0, slip_pts=0.5, commission=0.75, quality: dict | None = None):
        self.hist, self.pc, self.risk, self.p = list(hist_moves), prev_close, risk, p
        self.stop_pts, self.target_pts, self.slip, self.comm = stop_pts, target_pts, slip_pts, commission
        self.quality = quality or {}; self.s = LiveState(); self.closed = []

    def start_session(self, session):
        self.s = LiveState(session=session)
        self.sig = sigma_curve("tod", np.array(self.hist[-self.p.lookback:]), None, None, 78)

    def _ts(self, i):
        return (pd.Timestamp(self.s.session).tz_localize(ET) + pd.Timedelta(minutes=570 + i + 1)).strftime("%Y-%m-%d %H:%M")

    def on_bar(self, o, h, l, c, v):
        """Procesa la vela de 1 min recién CERRADA. Devuelve lista de eventos (dicts)."""
        s = self.s; s.bars.append((o, h, l, c, v)); i = len(s.bars) - 1; ev = []
        m = np.array(s.bars); up, dn = bands(m[0, 0], self.pc, self.sig, self.p.mult)
        if s.pos:
            hs = (l <= s.stop) if s.pos == 1 else (h >= s.stop)
            ht = (h >= s.target) if s.pos == 1 else (l <= s.target)
            if hs or ht:
                px = (min(o, s.stop) if s.pos == 1 else max(o, s.stop)) if hs else s.target
                ev.append(self._close(i, px - s.pos * self.slip, "SL" if hs else "TP"))
        if i >= 385:
            if s.pos:
                ev.append(self._close(i, c - s.pos * self.slip, "CIERRE"))
            return ev
        if (i + 1) % 5 == 0 and 570 + i + 1 >= self.p.first_check and (570 + i + 1 - 570) % self.p.step == 0:
            k = i // 5; b5 = m[: (k + 1) * 5].reshape(k + 1, 5, 5)
            ref = np.mean((b5[:, :, 1].max(1) + b5[:, :, 2].min(1) + b5[:, -1, 3]) / 3)
            refk = (max(up[k], ref) if s.pos == 1 else min(dn[k], ref)) if s.pos else None
            act, _ = decide(i, s.pos, c, up[k], dn[k], refk, self.p)
            if act == "exit":
                ev.append({"tipo": "INVALIDADA", "ts": self._ts(i), "id": s.signal_id, "texto": "Vuelve a la zona de ruido: cerrar a mercado"})
                ev.append(self._close(i, c - s.pos * self.slip, "SALIDA"))
            act, d = decide(i, s.pos, c, up[k], dn[k], None, self.p)
            if act == "enter":
                if not self.risk.can_trade():
                    ev.append({"tipo": "TRADING_DESACTIVADO", "ts": self._ts(i), "texto": self.risk.disabled_reason})
                else:
                    stop, tgt = c - d * self.stop_pts, c + d * self.target_pts
                    n = self.risk.size(c, stop)
                    sig = build_signal("MNQ", self._ts(i), d, "NOISE BAND MOMENTUM", c, stop, tgt, "—",
                                       [f"Cierre de 5 min {'sobre' if d == 1 else 'bajo'} la banda ({up[k] if d == 1 else dn[k]:,.2f})",
                                        "Revisión de media hora"],
                                       "Cierre de 5 min de vuelta en la zona o al otro lado de la media del día",
                                       n, self.risk.risk_usd(c, stop, n), self.quality)
                    if sig and n > 0:
                        s.pos, s.entry, s.stop, s.target, s.contracts, s.ts_in = d, c + d * self.slip, stop, tgt, n, self._ts(i)
                        s.signal_id = f"{s.session.date()}-{i}-{d}"
                        ev.append({"tipo": "SEÑAL", "ts": self._ts(i), "id": s.signal_id, "senal": sig})
                    else:
                        ev.append({"tipo": "NO_TRADE", "ts": self._ts(i), "texto": "Tamaño 0 o señal no válida"})
        return ev

    def _close(self, i, px, why):
        s = self.s
        pnl = (s.pos * (px - s.entry) * 2 - 2 * self.comm) * s.contracts
        self.risk.on_trade_closed(pnl)
        t = {"tipo": "CIERRE_OPERACION", "ts": self._ts(i), "id": s.signal_id, "motivo": why, "pnl": pnl, "salida": px,
             "entrada": s.entry, "direccion": s.pos, "contratos": s.contracts, "ts_in": s.ts_in}
        self.closed.append(t); s.pos = 0
        if not self.risk.can_trade():
            t["aviso"] = self.risk.disabled_reason
        return t

    def end_session(self):
        m = np.array(self.s.bars)
        if len(m) == 390:
            self.hist.append(np.abs(m.reshape(78, 5, 5)[:, -1, 3] / m[0, 0] - 1))
        if len(m):
            self.pc = m[-1, 3]
        self.risk.end_of_day()

    def snapshot(self) -> dict:
        """Estado para el panel: VWAP, rango de apertura (30 min), ATR, banda actual, posición."""
        m = np.array(self.s.bars) if self.s.bars else np.empty((0, 5))
        if not len(m):
            return {}
        vw, sd = session_vwap(m[:, 1], m[:, 2], m[:, 3], m[:, 4], np.zeros(len(m)))
        k = min((len(m) - 1) // 5, 77); up, dn = bands(m[0, 0], self.pc, self.sig, self.p.mult)
        return {"precio": m[-1, 3], "vwap": vw[-1], "vwap_sd": sd[-1], "or_high": m[:30, 1].max(), "or_low": m[:30, 2].min(),
                "atr14_1m": atr(m[:, 1], m[:, 2], m[:, 3], 14)[-1], "banda_sup": up[k], "banda_inf": dn[k],
                "posicion": self.s.pos, "entrada": self.s.entry, "stop": self.s.stop, "objetivo": self.s.target,
                "contratos": self.s.contracts, "pnl_dia": self.risk.day_pnl, "ops_dia": self.risk.day_trades,
                "riesgo_ok": self.risk.can_trade(), "motivo_bloqueo": self.risk.disabled_reason}
