import numpy as np

from src.backtesting.engine import Action, EngineConfig, RiskConfig, run
from src.backtesting.metrics import summary


def dia(precios, spread=0.25):
    p = np.asarray(precios, float); m = np.column_stack([p, p + spread, p - spread, p, np.ones_like(p)])
    return {"m": m, "n": len(p), "instrument_id": 1}


class Una:
    def __init__(self, i, d, stop, tgt): self.i, self.d, self.stop, self.tgt = i, d, stop, tgt
    def prepare(self, d, x): return True
    def on_bar(self, i, pos): return [Action("enter", self.d, self.stop, self.tgt, "t")] if i == self.i and not pos else []


SIN_COSTE = EngineConfig(slippage_ticks=0, commission=0)


def test_objetivo():
    t = run({"d": dia([100] * 5 + [100, 101, 102, 103] + [103] * 390)}, Una(4, 1, 98, 102), SIN_COSTE)
    assert t.iloc[0].reason == "TP" and t.iloc[0].pnl == 2 * 2


def test_stop_primero_si_toca_ambos():
    p = [100] * 5 + [100] * 395; d = dia(p); d["m"][6, 1] = 105; d["m"][6, 2] = 95
    t = run({"d": d}, Una(4, 1, 98, 102), SIN_COSTE)
    assert t.iloc[0].reason == "SL" and t.iloc[0].exit == 98


def test_hueco_en_stop():
    p = [100] * 5 + [100] + [90] * 394; d = dia(p)
    t = run({"d": d}, Una(5, 1, 98, None), SIN_COSTE)
    assert t.iloc[0].reason == "SL" and t.iloc[0].exit == 90     # el hueco se llena a la apertura, no al stop


def test_cierre_de_sesion_y_costes():
    t = run({"d": dia([100] * 400)}, Una(4, -1, 110, None), EngineConfig(slippage_ticks=2, commission=0.75))
    r = t.iloc[0]
    assert r.reason == "CIERRE" and r.bar_out == 385 and abs(r.pnl - (-(1.0) * 2 - 1.5)) < 1e-9


def test_next_open_no_usa_el_cierre():
    p = [100] * 5 + [100, 150] + [150] * 393
    t = run({"d": dia(p)}, Una(5, 1, 140 - 50, None), EngineConfig(fill="next_open", slippage_ticks=0, commission=0))
    assert t.iloc[0].entry == 150                       # entra a la apertura siguiente, no al cierre de la señal


def test_limite_de_operaciones_diarias():
    class Muchas(Una):
        def on_bar(self, i, pos): return [Action("enter", 1, 99.9, 100.1, "t")] if not pos else []
    t = run({"d": dia([100] * 400, spread=0.25)}, Muchas(0, 1, 0, 0), SIN_COSTE, RiskConfig(max_trades_day=3))
    assert len(t) == 3


def test_metricas_basicas():
    t = run({"d": dia([100] * 5 + [100, 101, 102, 103] + [103] * 390)}, Una(4, 1, 98, 102), SIN_COSTE)
    s = summary(t)
    assert s["trades"] == 1 and s["win_rate"] == 100 and s["net"] == 4
