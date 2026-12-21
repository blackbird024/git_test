import copy
import json
import os
from datetime import datetime, timedelta, timezone

from smc_bear.models import Candle

FIX = os.path.join(os.path.dirname(__file__), "fixtures")
T0 = datetime(2024, 1, 1, tzinfo=timezone.utc)
H4 = timedelta(hours=4)
M15 = timedelta(minutes=15)


def make_cfg(**overrides) -> dict:
    """Config SOLO para pruebas. ``overrides`` con claves 'a.b.c'."""
    with open(os.path.join(FIX, "config_test.json"), encoding="utf-8") as fh:
        cfg = json.load(fh)
    for path, val in overrides.items():
        cur = cfg
        parts = path.split("__")
        for p in parts[:-1]:
            cur = cur[p]
        cur[parts[-1]] = copy.deepcopy(val)
    return cfg


def h4_bars(rows, t0=T0):
    return [Candle(t0 + i * H4, t0 + (i + 1) * H4, *r) for i, r in enumerate(rows)]


def h4_to_m15(h4):
    """Genera 16 velas M15 por vela H4 siguiendo o->ext1->ext2->c (lineal).

    Alcista: o -> low -> high -> close. Bajista: o -> high -> low -> close.
    Los extremos caen dentro de una única vela M15; remuestrear devuelve el OHLC H4 exacto.
    """
    out = []
    for b in h4:
        e1, e2 = (b.low, b.high) if b.close >= b.open else (b.high, b.low)
        verts = [(0.0, b.open), (4.5, e1), (10.5, e2), (16.0, b.close)]

        def at(x):
            for (x0, y0), (x1, y1) in zip(verts, verts[1:]):
                if x0 <= x <= x1:
                    return y0 + (y1 - y0) * (x - x0) / (x1 - x0)

        for k in range(16):
            o, c = at(k), at(k + 1)
            inside = [y for x, y in verts if k < x < k + 1]
            t = b.open_time + k * M15
            out.append(Candle(t, t + M15, o, max([o, c] + inside), min([o, c] + inside), c))
    return out


# Escenario bajista diseñado a mano (ver tests/test_h4.py para los valores esperados)
SCENARIO = [
    (100.0, 101.0, 99.0, 100.5),    # 0
    (100.5, 101.0, 97.0, 97.5),     # 1 swing low 97 (confirmado en 2)
    (97.5, 99.0, 97.2, 98.8),       # 2
    (98.8, 103.0, 98.5, 102.5),     # 3
    (102.5, 106.0, 102.0, 103.0),   # 4 alcista, swing high 106 (confirmado en 5)
    (103.0, 103.4, 100.5, 101.0),   # 5
    (101.0, 104.0, 100.2, 103.5),   # 6 swing high interno 104 (confirmado en 7)
    (103.5, 103.8, 98.5, 99.0),     # 7
    (99.0, 99.5, 96.0, 96.5),       # 8 cierre < 97 => BOS bajista
    (96.5, 100.0, 96.0, 99.6),      # 9
    (99.6, 104.3, 99.5, 103.0),     # 10 barre IDM 104
    (103.0, 105.0, 102.5, 103.2),   # 11 toca POI (OB 102-106)
    (103.2, 103.5, 99.0, 99.5),     # 12 caída: confirmación M15
    (99.5, 100.0, 94.0, 94.5),      # 13
    (94.5, 95.0, 90.0, 91.0),       # 14
]
