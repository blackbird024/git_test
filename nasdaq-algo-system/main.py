"""NASDAQ ALGO SYSTEM — punto de entrada.

  python main.py validate [--symbol NQ]   → carga, valida y guarda parquet + informe de datos
"""
from __future__ import annotations

import argparse
import json
from dataclasses import asdict
from pathlib import Path

import yaml

from src.data.loader import load_sources
from src.data.validation import validar

ROOT = Path(__file__).resolve().parent


def cmd_validate(symbol: str) -> None:
    cfg = yaml.safe_load((ROOT / "config/settings.yaml").read_text())
    df = load_sources(cfg["data"]["sources"][symbol], ROOT)
    inf, tabla = validar(df)
    out = ROOT / cfg["data"]["processed_dir"]
    out.mkdir(parents=True, exist_ok=True)
    df.to_parquet(out / f"{symbol}_1m.parquet")
    rep = ROOT / "research/reports"
    rep.mkdir(parents=True, exist_ok=True)
    (rep / f"validacion_{symbol}_1m.json").write_text(json.dumps(asdict(inf), indent=2, ensure_ascii=False))
    tabla.to_csv(rep / f"huecos_rth_{symbol}.csv", index=False)
    print(json.dumps({k: v for k, v in asdict(inf).items() if k not in ("vencimientos", "saltos_en_vencimiento_pts")},
                     indent=2, ensure_ascii=False))
    print("vencimientos:", len(inf.vencimientos), "| salto medio absoluto en el cambio:",
          round(sum(abs(x) for x in inf.saltos_en_vencimiento_pts) / max(1, len(inf.saltos_en_vencimiento_pts)), 2), "pts")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    v = sp.add_parser("validate")
    v.add_argument("--symbol", default="NQ")
    a = ap.parse_args()
    if a.cmd == "validate":
        cmd_validate(a.symbol)
