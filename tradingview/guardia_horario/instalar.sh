#!/bin/bash
# Instala trading-guard: el script en /usr/local/sbin y un temporizador de systemd que lo ejecuta cada minuto.
# Uso: sudo ./instalar.sh        Desinstalar: sudo ./instalar.sh --quitar
set -euo pipefail
[[ $EUID -eq 0 ]] || { echo "Ejecuta con sudo: sudo ./instalar.sh"; exit 1; }
DIR="$(cd "$(dirname "$0")" && pwd)"

if [[ "${1:-}" == "--quitar" ]]; then
  systemctl disable --now trading-guard.timer 2>/dev/null || true
  sed -i -e '/# trading-guard/d' -e '/# bloqueo-permanente/d' /etc/hosts
  rm -f /etc/systemd/system/trading-guard.service /etc/systemd/system/trading-guard.timer /usr/local/sbin/trading-guard
  systemctl daemon-reload
  echo "trading-guard desinstalado y /etc/hosts limpio."
  exit 0
fi

cp /etc/hosts /etc/hosts.antes-de-trading-guard
install -m 755 "$DIR/trading-guard" /usr/local/sbin/trading-guard

cat > /etc/systemd/system/trading-guard.service <<'EOF'
[Unit]
Description=Bloqueo del bróker fuera del horario de trading

[Service]
Type=oneshot
ExecStart=/usr/local/sbin/trading-guard apply
EOF

cat > /etc/systemd/system/trading-guard.timer <<'EOF'
[Unit]
Description=Comprueba el horario de trading cada minuto

[Timer]
OnBootSec=30s
OnCalendar=*-*-* *:*:00
AccuracySec=5s
Persistent=true

[Install]
WantedBy=timers.target
EOF

systemctl daemon-reload
systemctl enable --now trading-guard.timer
/usr/local/sbin/trading-guard apply
echo "Instalado. Copia de seguridad de /etc/hosts en /etc/hosts.antes-de-trading-guard"
/usr/local/sbin/trading-guard status
