# Panel conectado a TradingView por webhook

## Cómo funciona
1. El indicador «Ruido NY» (opción «Enviar cada vela de 5 min por webhook») manda en cada cierre de vela de 5 min de
   la sesión un JSON con OHLCV y las bandas que calcula él mismo (por eso el receptor no necesita historial).
2. `python main.py webhook` recibe en `/webhook`, comprueba la clave, pasa la vela por el motor validado
   (`src/live/webhook.py`, réplica exacta del laboratorio: 3.111 ops, +29.207 $ en 2018-2026 con 1 MNQ), guarda en el
   diario como EN_VIVO, envía Telegram una sola vez por señal (solo velas de ≤ 15 min) y escribe `data/live_state.json`.
3. `python main.py dashboard` muestra la sección EN VIVO (verde/rojo/gris, bandas, entrada/SL/TP, riesgo, P&L).
4. Vigilancia: si en horario regular no llega ninguna vela en 12 min → alerta «feed desconectado».

## Requisitos
- Plan de TradingView con webhooks (de pago: Essential o superior).
- Un ordenador o VPS donde corra el receptor, con dirección pública HTTPS (TradingView solo envía a los puertos 80/443):
  un túnel (p. ej. `cloudflared tunnel --url http://localhost:8080`) o un VPS con dominio. Este contenedor no admite
  conexiones entrantes.
- Variables de entorno en esa máquina: WEBHOOK_SECRET (clave inventada por el usuario), y opcionalmente
  TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID y EQUITY. Nunca en el repositorio.
