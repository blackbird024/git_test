import numpy as np
import pandas as pd

from src.backtesting.validation import block_bootstrap_daily, bootstrap_pf_ci, pf, stress_costs, walk_forward


def _t(years, pnls):
    return pd.DataFrame({"session": pd.to_datetime([f"{y}-06-01" for y in years]), "pnl": pnls, "qty": 1})


def test_walk_forward_solo_usa_pasado():
    a = _t([2018] * 300 + [2019] * 300, [1.0] * 300 + [-1.0] * 300)      # A buena en 2018, mala en 2019
    b = _t([2018] * 300 + [2019] * 300, [-0.5, 1.0] * 150 + [1.0] * 300)  # B peor en 2018, buena en 2019
    oos, elec = walk_forward({"A": a, "B": b}, [2019])
    assert elec[0][1] == "A" and oos.pnl.sum() == -300        # elige con 2018 aunque 2019 la castigue


def test_pf_y_costes():
    assert pf(np.array([2.0, -1.0])) == 2.0
    t = pd.DataFrame({"pnl": [10.0], "qty": [2]})
    assert stress_costs(t, 1).iloc[0] == 10 - 2 * 0.5 * 2


def test_bootstrap_formas():
    tot, dd = block_bootstrap_daily(np.ones(100), 50, 10, 60)
    assert np.allclose(tot, 60) and (dd == 0).all()
    lo, med, hi = bootstrap_pf_ci(np.array([2.0, -1.0] * 50), 200)
    assert lo <= med <= hi
