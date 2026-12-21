"""Resumen estadístico de una simulación (sin interpretación de rentabilidad futura)."""
from __future__ import annotations

from collections import Counter

DISCLAIMER = ("AVISO: resultados de una simulación histórica/paper con reglas parcialmente provisionales. "
              "No constituyen garantía ni predicción de rentabilidad futura. No incluyen todos los costes "
              "ni condiciones reales de ejecución.")


def summarize(trades: list[dict], discards: list[dict], initial_equity: float, entries: list[dict]) -> dict:
    closed = [t for t in trades if t.get("pnl") is not None]
    wins = [t for t in closed if t["pnl"] > 0]
    losses = [t for t in closed if t["pnl"] <= 0]
    gp = sum(t["pnl"] for t in wins)
    gl = -sum(t["pnl"] for t in losses)
    eq = peak = initial_equity
    mdd = 0.0
    for t in closed:
        eq += t["pnl"]
        peak = max(peak, eq)
        mdd = max(mdd, (peak - eq) / peak if peak > 0 else 0.0)
    rs = [t["r_multiple"] for t in closed if t.get("r_multiple") is not None]
    return {
        "disclaimer": DISCLAIMER,
        "entry_signals": len(entries),
        "trades": len(closed),
        "wins": len(wins), "losses": len(losses),
        "win_rate": len(wins) / len(closed) if closed else None,
        "net_pnl": gp - gl, "gross_profit": gp, "gross_loss": gl,
        "profit_factor": gp / gl if gl > 0 else None,
        "avg_r": sum(rs) / len(rs) if rs else None,
        "max_drawdown_pct_closed_trades": mdd * 100,
        "final_equity": initial_equity + gp - gl,
        "exit_reasons": dict(Counter(t["exit_reason"] for t in closed)),
        "closed_at_end_of_data": sum(1 for t in closed if t["exit_reason"] == "FIN_DE_DATOS"),
        "discards_by_code": dict(Counter(d["code"] for d in discards)),
    }


def to_markdown(summary: dict, violations: list[str], quality: dict, pending: list[str]) -> str:
    lines = ["# Informe de simulación SMC bajista H4/M15", "", f"> {summary['disclaimer']}", "",
             "## Datos", ""]
    lines += [f"- {k}: {v}" for k, v in quality.items()]
    lines += ["", "## Resultados", ""]
    for k, v in summary.items():
        if k in ("disclaimer", "exit_reasons", "discards_by_code"):
            continue
        lines.append(f"- {k}: {round(v, 4) if isinstance(v, float) else v}")
    lines += ["", "### Salidas", ""] + [f"- {k}: {v}" for k, v in summary["exit_reasons"].items()]
    lines += ["", "### Descartes por motivo", ""] + [f"- {k}: {v}" for k, v in summary["discards_by_code"].items()]
    lines += ["", "## Verificación de invariantes", ""]
    lines += ([f"- VIOLACIÓN: {x}" for x in violations] if violations else
              ["- OK: ninguna entrada antes del evento H4; todas las entradas SHORT con H4 bajista y listo."])
    if pending:
        lines += ["", "## Avisos de configuración", ""] + [f"- {p}" for p in pending]
    return "\n".join(lines) + "\n"
