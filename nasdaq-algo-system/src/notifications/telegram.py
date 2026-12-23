"""Alertas por Telegram. El token y el chat se leen de variables de entorno (TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID);
nunca se escriben en el código ni en el repositorio. Sin credenciales funciona en modo simulado (solo registro)."""
from __future__ import annotations

import json
import os
import urllib.parse
import urllib.request
from pathlib import Path

LOG = Path(__file__).resolve().parents[2] / "logs" / "alertas.log"


def send(text: str, dry_run: bool | None = None) -> bool:
    token, chat = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    dry = dry_run if dry_run is not None else not (token and chat)
    LOG.parent.mkdir(exist_ok=True)
    with LOG.open("a") as f:
        f.write(("[SIMULADO] " if dry else "[ENVIADO] ") + text.replace("\n", " | ") + "\n")
    if dry:
        return False
    data = urllib.parse.urlencode({"chat_id": chat, "text": text}).encode()
    try:
        with urllib.request.urlopen(f"https://api.telegram.org/bot{token}/sendMessage", data=data, timeout=10) as r:
            return json.load(r).get("ok", False)
    except Exception as e:                       # nunca tumba el motor por un fallo de red
        with LOG.open("a") as f:
            f.write(f"[ERROR] {type(e).__name__}\n")
        return False
