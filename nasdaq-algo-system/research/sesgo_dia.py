"""¿Qué método acierta la dirección del RESTO del día en NQ (2018-2026)? Sin información futura: cada señal se mide a
una hora T con lo que se sabe en T; el resultado es el movimiento desde el cierre de T hasta el cierre de las 16:00.
Métodos: ayer (dirección de la sesión anterior), hueco (apertura vs cierre de ayer), apertura→T, lado del VWAP en T,
fuera de la banda de ruido en T (si está dentro: sin sesgo), y el combo banda + VWAP de acuerdo."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from src.data.days import session_matrices
from src.indicators.core import session_vwap
from src.strategies.noise_band import bands, sigma_curve
D = session_matrices(ROOT / "data/processed/NQ_1m.parquet")
rows, hist, pc, prev_ret = [], [], None, None
for d, x in D.items():
    m = x["m"]; full = x["n"] == 390 and not np.isnan(m[:, 3]).any()
    if full and len(hist) >= 14 and pc is not None and prev_ret is not None:
        b = m.reshape(78, 5, 5); c5 = b[:, -1, 3]
        vw, _ = session_vwap(b[:, :, 1].max(1), b[:, :, 2].min(1), c5, b[:, :, 4].sum(1), np.zeros(78))
        up, dn = bands(m[0, 0], pc, sigma_curve("tod", np.array(hist[-14:]), None, None, 78), 1.0)
        for T, k in (("10:00", 5), ("10:30", 11), ("11:00", 17), ("12:00", 29)):
            fut = c5[-1] - c5[k]
            ruido = 1 if c5[k] > up[k] else -1 if c5[k] < dn[k] else 0
            vws = np.sign(c5[k] - vw[k])
            rows.append({"T": T, "fut": fut, "ayer": np.sign(prev_ret), "hueco": np.sign(m[0, 0] - pc),
                         "apertura→T": np.sign(c5[k] - m[0, 0]), "lado VWAP": vws, "banda de ruido": ruido,
                         "banda + VWAP": ruido if ruido and ruido == vws else 0})
    if full: hist.append(np.abs(m.reshape(78, 5, 5)[:, -1, 3] / m[0, 0] - 1))
    last = m[~np.isnan(m[:, 3])]
    if len(last):
        prev_ret = last[-1, 3] - m[0, 0] if full else prev_ret; pc = last[-1, 3]
t = pd.DataFrame(rows); out = []
for T, g in t.groupby("T"):
    for met in ("ayer", "hueco", "apertura→T", "lado VWAP", "banda de ruido", "banda + VWAP"):
        s = g[g[met] != 0]
        hit = 100 * (np.sign(s.fut) == s[met]).mean(); pts = (s.fut * s[met]).mean()
        out.append((T, met, round(100 * len(s) / len(g)), round(hit, 1), round(pts, 1)))
R = pd.DataFrame(out, columns=["hora T (NY)", "método", "% días con sesgo", "acierto %", "puntos medios a favor hasta el cierre"])
print(R.to_string(index=False))
(ROOT / "research/reports/sesgo_dia.md").write_text("# Sesgo del día · NQ 2018-2026\n\n" + __doc__ + "\n\n" + R.to_markdown(index=False) + "\n")
