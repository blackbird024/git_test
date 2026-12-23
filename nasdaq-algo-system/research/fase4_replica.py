"""Fase 4 · comprobación: el módulo noise_band reproduce el resultado del laboratorio (zona de ruido 50/100 con salida
por banda/media, 1 MNQ, 1,75 pts de coste, revisiones cada 30 min, stop/objetivo comprobados con velas de 5 min y el
stop primero). Referencia del laboratorio: +29.208 $ (run_ruido_indicador_check.py). Esto es una comprobación del
código, no la validación de la estrategia (fases 6-8)."""
import sys
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from src.data.days import session_matrices
from src.strategies.noise_band import NoiseParams, bands, decide, sigma_curve

D = session_matrices(ROOT / "data/processed/NQ_1m.parquet")
p = NoiseParams(); COSTE = 1.75
hist, pc, tot, n, años = [], None, 0.0, 0, {}
for d, x in D.items():
    m = x["m"]
    full = x["n"] == 390 and not np.isnan(m[:, 3]).any()
    if full and len(hist) >= 14 and pc is not None and d.year >= 2018:
        b5 = m.reshape(78, 5, 5)
        o5, h5, l5, c5 = b5[:, 0, 0], b5[:, :, 1].max(1), b5[:, :, 2].min(1), b5[:, -1, 3]
        sig = sigma_curve("tod", np.array(hist[-14:]), None, None, 78)
        up, dn = bands(m[0, 0], pc, sig, 1.0)
        ref = np.cumsum((h5 + l5 + c5) / 3) / np.arange(1, 79)
        pos, ent, r = 0, 0.0, 0.0
        for k in range(78):
            if pos:
                if (l5[k] <= ent - 50) if pos == 1 else (h5[k] >= ent + 50): r += -50 - COSTE; pos = 0; n += 1
                elif (h5[k] >= ent + 100) if pos == 1 else (l5[k] <= ent - 100): r += 100 - COSTE; pos = 0; n += 1
            end = 570 + 5 * (k + 1)
            if 600 <= end <= 930 and (end - 570) % 30 == 0:
                refk = max(up[k], ref[k]) if pos == 1 else min(dn[k], ref[k])
                act, dd = decide(5 * k + 4, pos, c5[k], up[k], dn[k], refk if pos else None, p)
                if act == "exit": r += pos * (c5[k] - ent) - COSTE; pos = 0; n += 1
                act, dd = decide(5 * k + 4, pos, c5[k], up[k], dn[k], None, p)
                if act == "enter": pos, ent = dd, c5[k]
            if end == 955 and pos: r += pos * (c5[k] - ent) - COSTE; pos = 0; n += 1
        tot += r * 2; años[d.year] = años.get(d.year, 0) + r * 2
    if full:
        b5c = m.reshape(78, 5, 5)[:, -1, 3]; hist.append(np.abs(b5c / m[0, 0] - 1))
    last = m[~np.isnan(m[:, 3])]
    if len(last): pc = last[-1, 3]
print(f"operaciones {n} · total {tot:+.0f} $ (laboratorio: +29.208 $)")
print({k: round(v) for k, v in años.items()})
