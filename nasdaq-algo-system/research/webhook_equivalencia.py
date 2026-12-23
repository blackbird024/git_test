"""El receptor de webhooks (velas de 5 min con bandas) debe reproducir la lógica validada. Se simulan los mensajes que
enviaría TradingView para 2018-2026 (bandas calculadas como el indicador) y se pasan por Live5m con 1 MNQ fijo."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from src.data.days import session_matrices
from src.live.webhook import Live5m
from src.risk.manager import RiskLimits, RiskManager
from src.strategies.noise_band import bands, sigma_curve
D = session_matrices(ROOT / "data/processed/NQ_1m.parquet")
eng = Live5m(RiskManager(RiskLimits(risk_per_trade_pct=100, max_contracts=1, max_trades_per_day=99, max_consecutive_losses=99, max_daily_loss_pct=100), 50_000))
hist, pc, pnl = [], None, []
for d, x in D.items():
    m = x["m"]; full = x["n"] == 390 and not np.isnan(m[:, 3]).any()
    if full and len(hist) >= 14 and pc is not None:
        b = m.reshape(78, 5, 5); o5, h5, l5, c5 = b[:, 0, 0], b[:, :, 1].max(1), b[:, :, 2].min(1), b[:, -1, 3]
        up, dn = bands(m[0, 0], pc, sigma_curve("tod", np.array(hist[-14:]), None, None, 78), 1.0)
        mean = np.cumsum((h5 + l5 + c5) / 3) / np.arange(1, 79)
        t0 = pd.Timestamp(d).tz_localize("America/New_York")
        for k in range(78):
            end = 570 + 5 * (k + 1)
            msg = {"t": int((t0 + pd.Timedelta(minutes=end)).timestamp() * 1000), "end": end, "o": o5[k], "h": h5[k], "l": l5[k],
                   "c": c5[k], "v": 0, "ub": up[k], "lb": dn[k], "media": mean[k], "chk": 600 <= end <= 930 and (end - 570) % 30 == 0,
                   "lim": 930, "fin": 955}
            for e in eng.on_bar(msg):
                if e["tipo"] == "CIERRE_OPERACION":
                    pnl.append(e["pnl"])
    if full: hist.append(np.abs(m.reshape(78, 5, 5)[:, -1, 3] / m[0, 0] - 1))
    last = m[~np.isnan(m[:, 3])]
    if len(last): pc = last[-1, 3]
print(f"Receptor de webhooks (simulado 2018-2026, 1 MNQ): {len(pnl)} ops, neto {sum(pnl):+.0f} $ · laboratorio +29.208 $ (3.118 ops)")
