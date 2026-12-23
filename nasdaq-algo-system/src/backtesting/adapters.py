"""Adaptadores de estrategia para el motor: prepare(sesión, datos) → bool y on_bar(i, pos) → [Action]."""
from __future__ import annotations

import numpy as np

from src.backtesting.engine import Action
from src.strategies.noise_band import NoiseParams, bands, checkpoint_minutes, decide, sigma_curve
from src.strategies.orb import ORBParams, orb_signals


class NoiseStrategy:
    """Banda de ruido método 'tod' con referencia = media de hlc3 de las velas de 5 min (como el laboratorio)."""

    def __init__(self, p: NoiseParams = NoiseParams(), stop_pts: float = 50, target_pts: float | None = 100):
        self.p, self.stop_pts, self.target_pts = p, stop_pts, target_pts
        self.hist, self.pc = [], None
        self.checks = set(checkpoint_minutes(p))

    def prepare(self, d, x) -> bool:
        m = x["m"]; ok = False
        full = x["n"] == 390 and not np.isnan(m[:, 3]).any()
        if full and len(self.hist) >= self.p.lookback and self.pc is not None:
            b = m.reshape(78, 5, 5); h5, l5, c5 = b[:, :, 1].max(1), b[:, :, 2].min(1), b[:, -1, 3]
            sig = sigma_curve("tod", np.array(self.hist[-self.p.lookback:]), None, None, 78) * 1.0
            self.up, self.dn = bands(m[0, 0], self.pc, sig, self.p.mult)
            self.ref = np.cumsum((h5 + l5 + c5) / 3) / np.arange(1, 79); self.c5 = c5; ok = True
        if full:
            self.hist.append(np.abs(m.reshape(78, 5, 5)[:, -1, 3] / m[0, 0] - 1))
        last = m[~np.isnan(m[:, 3])]
        if len(last):
            self.pc = last[-1, 3]
        return ok

    def on_bar(self, i, pos):
        if i not in self.checks:
            return []
        k = i // 5; c = self.c5[k]; out = []
        ref = (max(self.up[k], self.ref[k]) if pos == 1 else min(self.dn[k], self.ref[k])) if (pos and self.p.exit_ref == "mean") else None
        act, _ = decide(i, pos, c, self.up[k], self.dn[k], ref, self.p)
        if act == "exit":
            out.append(Action("exit")); pos = 0
        act, d = decide(i, pos, c, self.up[k], self.dn[k], None, self.p)
        if act == "enter":
            out.append(Action("enter", d, c - d * self.stop_pts, c + d * self.target_pts if self.target_pts else None, "Banda de ruido"))
        return out


class ORBStrategy:
    def __init__(self, p: ORBParams = ORBParams()):
        self.p = p

    def prepare(self, d, x) -> bool:
        m = x["m"]
        if x["n"] < 380:
            return False
        self.sig = {s.bar: s for s in orb_signals(d, m, self.p)}
        return True

    def on_bar(self, i, pos):
        s = self.sig.get(i)
        return [Action("enter", s.direction, s.stop, s.target, s.strategy, s.features)] if s and not pos else []
