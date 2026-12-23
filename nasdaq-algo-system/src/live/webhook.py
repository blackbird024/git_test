"""Receptor de webhooks de TradingView → motor en vivo → diario (EN_VIVO) → Telegram → panel.

TradingView (indicador «Ruido NY» con «Enviar cada vela de 5 min por webhook» activado) envía en cada cierre de vela
de 5 min un JSON con OHLCV y las bandas que calcula el propio indicador (no hace falta historial aquí).
También reenvía los textos de alerta normales del indicador; se guardan como notas.

Seguridad: se exige la clave `s` igual a la variable de entorno WEBHOOK_SECRET. Sin ella se rechaza todo.
Ejecución: NO hay órdenes; solo señales. Telegram solo para velas recientes (≤ 15 min), nunca para reenvíos viejos.
Lanzar:  WEBHOOK_SECRET=... python main.py webhook --port 8080   (exponer con un túnel HTTPS o un VPS)
"""
from __future__ import annotations

import json
import os
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from zoneinfo import ZoneInfo

from src.journal import alert_once, conn, save_signal, save_trade
from src.notifications.telegram import send
from src.risk.manager import RiskLimits, RiskManager
from src.signals.generator import build_signal

ROOT = Path(__file__).resolve().parents[2]
STATE = ROOT / "data" / "live_state.json"
NY = ZoneInfo("America/New_York")


@dataclass
class Live5m:
    """Máquina de estados de la banda de ruido sobre velas de 5 min con bandas recibidas (lógica validada)."""
    risk: RiskManager
    stop_pts: float = 50.0
    target_pts: float = 100.0
    slip: float = 0.5
    commission: float = 0.75
    salida_banda: bool = True
    pos: int = 0
    entry: float | None = None
    stop: float | None = None
    target: float | None = None
    qty: int = 0
    sid: str | None = None
    ts_in: str | None = None
    session: str | None = None
    last: dict = field(default_factory=dict)

    def on_bar(self, b: dict) -> list[dict]:
        ts = datetime.fromtimestamp(b["t"] / 1000, timezone.utc).astimezone(NY)
        ev, ses = [], ts.date().isoformat()
        if ses != self.session:
            if self.session is not None:
                self.risk.end_of_day()
            self.session, self.pos = ses, 0
        tss = ts.strftime("%Y-%m-%d %H:%M")
        if self.pos:
            hs = b["l"] <= self.stop if self.pos == 1 else b["h"] >= self.stop
            ht = b["h"] >= self.target if self.pos == 1 else b["l"] <= self.target
            if hs or ht:
                px = (min(b["o"], self.stop) if self.pos == 1 else max(b["o"], self.stop)) if hs else self.target
                ev.append(self._close(tss, px - self.pos * self.slip, "SL" if hs else "TP"))
        if b.get("chk"):
            c = b["c"]
            if self.pos and self.salida_banda and b["end"] <= b.get("lim", 930):
                fuera = c < max(b["ub"], b["media"]) if self.pos == 1 else c > min(b["lb"], b["media"])
                if fuera:
                    ev.append({"tipo": "INVALIDADA", "ts": tss, "id": self.sid, "texto": "Vuelve a la zona: cerrar a mercado"})
                    ev.append(self._close(tss, c - self.pos * self.slip, "SALIDA"))
            if not self.pos and b["end"] <= b.get("lim", 930) and (c > b["ub"] or c < b["lb"]):
                d = 1 if c > b["ub"] else -1
                if not self.risk.can_trade():
                    ev.append({"tipo": "TRADING_DESACTIVADO", "ts": tss, "texto": self.risk.disabled_reason})
                else:
                    stop, tgt = c - d * self.stop_pts, c + d * self.target_pts
                    n = self.risk.size(c, stop)
                    s = build_signal("MNQ", tss, d, "NOISE BAND MOMENTUM", c, stop, tgt, "—",
                                     [f"Cierre de 5 min {'sobre' if d == 1 else 'bajo'} la banda ({b['ub'] if d == 1 else b['lb']:,.2f})"],
                                     "Cierre de 5 min de vuelta en la zona o al otro lado de la media del día", n,
                                     self.risk.risk_usd(c, stop, n))
                    if s and n > 0:
                        self.pos, self.entry, self.stop, self.target, self.qty = d, c + d * self.slip, stop, tgt, n
                        self.sid, self.ts_in = f"{ses}-{b['end']}-{d}", tss
                        ev.append({"tipo": "SEÑAL", "ts": tss, "id": self.sid, "senal": s})
            elif not self.pos and (c > b["ub"] or c < b["lb"]):
                ev.append({"tipo": "NO_TRADE", "ts": tss, "texto": "Fuera de la banda después de la última hora de entrada"})
        if b["end"] >= b.get("fin", 955) and self.pos:
            ev.append(self._close(tss, b["c"] - self.pos * self.slip, "CIERRE"))
        self.last = {**b, "ts_ny": tss}
        return ev

    def _close(self, tss, px, why):
        pnl = (self.pos * (px - self.entry) * 2 - 2 * self.commission) * self.qty
        self.risk.on_trade_closed(pnl)
        e = {"tipo": "CIERRE_OPERACION", "ts": tss, "id": self.sid, "motivo": why, "pnl": pnl, "salida": px,
             "entrada": self.entry, "direccion": self.pos, "contratos": self.qty, "ts_in": self.ts_in}
        if not self.risk.can_trade():
            e["aviso"] = self.risk.disabled_reason
        self.pos = 0
        return e

    def state(self) -> dict:
        return {"actualizado_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "ultima_vela": self.last,
                "posicion": self.pos, "entrada": self.entry, "stop": self.stop, "objetivo": self.target, "contratos": self.qty,
                "pnl_dia": self.risk.day_pnl, "ops_dia": self.risk.day_trades, "saldo": self.risk.equity,
                "riesgo_ok": self.risk.can_trade(), "motivo_bloqueo": self.risk.disabled_reason}


class Receiver:
    def __init__(self, engine: Live5m, secret: str, db=None, sender=send, max_age_min: float = 15):
        self.eng, self.secret, self.c, self.sender, self.max_age = engine, secret, conn(db) if db else conn(), sender, max_age_min
        self.last_rx = time.time(); self.lock = threading.Lock()

    def handle(self, body: str) -> tuple[int, str]:
        try:
            msg = json.loads(body)
        except json.JSONDecodeError:
            return 400, "solo JSON"                    # los textos sueltos no llevan clave: se rechazan
        if not self.secret or msg.get("s") != self.secret:
            return 403, "clave incorrecta"
        if msg.get("type") != "bar":
            return 400, "tipo desconocido"
        with self.lock:
            self.last_rx = time.time()
            reciente = (time.time() * 1000 - msg["t"]) <= self.max_age * 60_000
            tx = (lambda t: self.sender(t)) if reciente else (lambda t: send(t, dry_run=True))
            for ev in self.eng.on_bar(msg):
                if ev["tipo"] == "SEÑAL":
                    save_signal(self.c, ev["id"], "EN_VIVO", ev["ts"], ev["senal"].to_dict())
                    alert_once(self.c, f"vivo-senal-{ev['id']}", ev["ts"], "[EN VIVO · señal, no es una orden]\n" + ev["senal"].alert_text(), tx)
                elif ev["tipo"] == "CIERRE_OPERACION":
                    save_trade(self.c, "EN_VIVO", sesion=ev["ts"][:10], ts_in=ev["ts_in"], ts_out=ev["ts"], direccion=ev["direccion"],
                               contratos=ev["contratos"], entrada=ev["entrada"], salida=ev["salida"], motivo=ev["motivo"],
                               pnl=ev["pnl"], estrategia="NOISE BAND MOMENTUM")
                    alert_once(self.c, f"vivo-cierre-{ev['id']}", ev["ts"], f"[EN VIVO] {ev['motivo']} · {ev['pnl']:+.0f} $ (simulado)", tx)
                    if ev.get("aviso"):
                        alert_once(self.c, f"vivo-aviso-{ev['ts'][:10]}-{ev['aviso']}", ev["ts"], f"[EN VIVO] Trading desactivado: {ev['aviso']}", tx)
                elif ev["tipo"] in ("INVALIDADA", "TRADING_DESACTIVADO"):
                    alert_once(self.c, f"vivo-{ev['tipo']}-{ev.get('id') or ev['ts']}", ev["ts"], f"[EN VIVO] {ev['tipo']}: {ev['texto']}", tx)
            STATE.parent.mkdir(exist_ok=True); STATE.write_text(json.dumps(self.eng.state(), ensure_ascii=False, default=str))
        return 200, "ok"

    def watchdog(self, now_ny: datetime) -> bool:
        """En horario regular, si no llega ninguna vela en 12 min → alerta de feed desconectado (una por día)."""
        m = now_ny.hour * 60 + now_ny.minute
        if now_ny.weekday() < 5 and 580 <= m <= 955 and time.time() - self.last_rx > 12 * 60:
            return alert_once(self.c, f"feed-{now_ny.date()}", now_ny.isoformat(), "[EN VIVO] Sin datos de TradingView desde hace 12 min: feed desconectado", self.sender)
        return False


def serve(port: int = 8080):
    secret = os.environ.get("WEBHOOK_SECRET", "")
    if not secret:
        raise SystemExit("Define WEBHOOK_SECRET antes de arrancar (misma clave que en el indicador).")
    rx = Receiver(Live5m(RiskManager(RiskLimits(), float(os.environ.get("EQUITY", 50_000)))), secret)

    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            if self.path != "/webhook":
                self.send_response(404); self.end_headers(); return
            n = int(self.headers.get("Content-Length", 0))
            code, txt = rx.handle(self.rfile.read(n).decode("utf-8", "replace"))
            self.send_response(code); self.end_headers(); self.wfile.write(txt.encode())

        def log_message(self, *a):
            pass

    def vigila():
        while True:
            time.sleep(60); rx.watchdog(datetime.now(NY))
    threading.Thread(target=vigila, daemon=True).start()
    print(f"Receptor en http://0.0.0.0:{port}/webhook (expónlo con HTTPS: túnel o VPS)")
    ThreadingHTTPServer(("0.0.0.0", port), H).serve_forever()
