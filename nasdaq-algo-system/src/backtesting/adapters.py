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


class NoiseStrategyGen(NoiseStrategy):
    """Banda de ruido con método de volatilidad configurable ('tod' | 'atr' | 'rv'). ATR y volatilidad realizada usan
    las `lookback` sesiones RTH ANTERIORES (máximo/mínimo/cierre de 09:30-16:00)."""

    def __init__(self, p: NoiseParams = NoiseParams(), stop_pts=50, target_pts=100):
        super().__init__(p, stop_pts, target_pts)
        self.daily = []                                   # (high, low, close) de sesiones anteriores

    def prepare(self, d, x) -> bool:
        if self.p.method == "tod":
            return super().prepare(d, x)
        m = x["m"]; ok = False
        full = x["n"] == 390 and not np.isnan(m[:, 3]).any()
        if full and len(self.daily) > self.p.lookback and self.pc is not None:
            dh = np.array(self.daily[-(self.p.lookback + 1):])
            pcs = dh[:-1, 2]; hs, ls, cs = dh[1:, 0], dh[1:, 1], dh[1:, 2]
            tr = np.maximum(hs - ls, np.maximum(abs(hs - pcs), abs(ls - pcs)))
            sig = sigma_curve(self.p.method, None, tr.mean() / m[0, 0], np.std(np.diff(np.log(dh[:, 2]))), 390)
            sig5 = sig[4::5]
            b = m.reshape(78, 5, 5); h5, l5, c5 = b[:, :, 1].max(1), b[:, :, 2].min(1), b[:, -1, 3]
            self.up, self.dn = bands(m[0, 0], self.pc, sig5, self.p.mult)
            self.ref = np.cumsum((h5 + l5 + c5) / 3) / np.arange(1, 79); self.c5 = c5; ok = True
        if full:
            self.daily.append((np.nanmax(m[:, 1]), np.nanmin(m[:, 2]), m[-1, 3]))
        last = m[~np.isnan(m[:, 3])]
        if len(last):
            self.pc = last[-1, 3]
        return ok


class VWAPStrategy:
    """VWAP como entrada (solo para medir las dos interpretaciones por separado, velas de 5 min):
    'trend': entra cuando la aceptación pasa a ±1 con la pendiente del mismo signo; stop/objetivo fijos.
    'revert': entra contra el precio si |dist| > k σ; objetivo = VWAP en el momento de la señal; stop fijo."""

    def __init__(self, mode="trend", stop_pts=50, target_pts=100, last_entry=720, k=2.0):
        from src.strategies.vwap import VWAPParams
        self.mode, self.stop_pts, self.target_pts, self.last_entry, self.vp = mode, stop_pts, target_pts, last_entry, VWAPParams(revert_k=k)

    def prepare(self, d, x) -> bool:
        from src.strategies.vwap import vwap_context
        m = x["m"]
        if x["n"] != 390 or np.isnan(m[:, 3]).any():
            return False
        b = m.reshape(78, 5, 5)
        self.c5 = b[:, -1, 3]
        self.ctx = vwap_context(b[:, :, 1].max(1), b[:, :, 2].min(1), self.c5, b[:, :, 4].sum(1), self.vp)
        self.done = set()
        return True

    def on_bar(self, i, pos):
        if (i + 1) % 5 or pos or 570 + i + 1 > self.last_entry:
            return []
        k = i // 5; c = self.c5[k]
        if self.mode == "trend":
            a = self.ctx["accept"][k]; prev = self.ctx["accept"][k - 1] if k else 0
            s = self.ctx["slope"][k]
            if a != 0 and a != prev and not np.isnan(s) and np.sign(s) == a:
                return [Action("enter", int(a), c - a * self.stop_pts, c + a * self.target_pts, "VWAP tendencia")]
        else:
            from src.strategies.vwap import reversion_signal
            d = reversion_signal(self.ctx, k, self.vp)
            if d and k not in self.done:
                self.done.add(k)
                return [Action("enter", d, c - d * self.stop_pts, float(self.ctx["vwap"][k]), "VWAP reversión")]
        return []


class FilteredNoise(NoiseStrategyGen):
    """Banda de ruido con un filtro de contexto aplicado SOLO a las entradas (las salidas no cambian).
    filtros: 'vwap' (cierre al lado del VWAP y pendiente a favor), 'regimen_no_trade' (salta INESTABLE/NO_TRADE),
    'regimen_contra' (no entra contra una tendencia clasificada en sentido opuesto), 'vol_baja' (salta VOL_BAJA),
    'regimen_a_favor' (solo entra si el régimen es tendencia a favor)."""

    def __init__(self, features: dict, filtro: str, p: NoiseParams = NoiseParams(), stop_pts=50, target_pts=100):
        super().__init__(p, stop_pts, target_pts)
        self.F, self.filtro = features, filtro

    def prepare(self, d, x):
        ok = super().prepare(d, x)
        self.f = self.F.get(d)
        return ok and self.f is not None

    def on_bar(self, i, pos):
        acts = super().on_bar(i, pos)
        out = []
        for a in acts:
            if a.kind == "enter":
                k = i // 5; r = self.f["regime"]; vw = self.f["vwap"]; d = a.direction
                dirn = r["direccion"][k]
                bloquea = {
                    "vwap": not ((self.c5[k] - vw["vwap"][k]) * d > 0 and not np.isnan(vw["slope"][k]) and np.sign(vw["slope"][k]) == d),
                    "regimen_no_trade": bool(r["no_trade"][k]),
                    "regimen_contra": (d == 1 and dirn == "TENDENCIA_BAJISTA") or (d == -1 and dirn == "TENDENCIA_ALCISTA"),
                    "vol_baja": r["volatilidad"][k] == "VOL_BAJA",
                    "regimen_a_favor": not ((d == 1 and dirn == "TENDENCIA_ALCISTA") or (d == -1 and dirn == "TENDENCIA_BAJISTA")),
                }[self.filtro]
                a.info = {"regimen": dirn, "volatilidad": r["volatilidad"][k]}
                if bloquea:
                    continue
            out.append(a)
        return out


class EMAVWAPStrategy:
    """Adaptador del cruce EMA + VWAP: decide al cierre de cada vela de 5 min."""

    def __init__(self, pre: dict, p):
        self.pre, self.p = pre, p

    def prepare(self, d, x) -> bool:
        self.x = self.pre.get(d)
        return self.x is not None

    def on_bar(self, i, pos):
        from src.strategies.ema_vwap import decide as dec
        if (i + 1) % 5:
            return []
        act, v = dec(self.x, i // 5, pos, self.p)
        if act == "exit":
            return [Action("exit")]
        if act == "enter":
            d, stop, tgt = v
            return [Action("enter", d, stop, tgt, f"EMA {self.p.fast}/{self.p.slow} + VWAP")]
        return []
