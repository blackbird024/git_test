# Plan de prueba en papel · Zona de ruido NY (MNQ)

**Objetivo:** durante 4 semanas (≈ 20 sesiones) comprobar que en vivo las señales, las ejecuciones y tu disciplina
coinciden con el backtest. El resultado en dinero de un mes NO es el criterio: en el backtest 1 de cada 3 meses es negativo.

## Reglas (no se tocan durante la prueba)
| | |
|---|---|
| Mercado | MNQ1!, gráfico de 5 min, **1 contrato** |
| Banda | ruido medio de 14 días desde la apertura de las 15:30 (Italia/España) |
| Decisión | al cierre de cada media hora: 16:00, 16:30 … 21:30 (Italia/España) |
| Entrada | cierre fuera de la banda → a favor, a mercado en cuanto llega la alerta |
| Salida | vuelve dentro de la banda / cruza la media del día · **stop 50 pts** · **objetivo 100 pts (1:2)** · 21:55 |
| Reentrada | sí, en la siguiente media hora si vuelve a cumplir |
| Días sin operar | medias jornadas (24-dic, viernes tras Acción de Gracias, 3-jul): el backtest no las opera |

Backtest 2018-2026 con objetivo 1:2: acierto 40 %, +8-9 $/operación, 8 de 9 años positivos, peor racha −1.642 $
(13 stops seguidos), APEX 50K con 1 MNQ: aprueba 69 % y no pierde la cuenta en la simulación.

## Preparación (una vez)
1. TradingView → Pine Editor → pegar `tradingview/RuidoNY_Stop50_Estrategia.pine` → Añadir al gráfico (MNQ1!, 5 min).
   Comprueba en Ajustes: stop 50, objetivo 100, «salir también si cruza la media» activado.
2. Cuenta: **Paper Trading de TradingView** (no Tradovate). El bloqueador solo corta Tradovate, así que puedes
   practicar en papel a cualquier hora sin tocarlo.
3. Alerta: Alerta → condición «Ruido NY S50» → «Solo órdenes ejecutadas» → mensaje `{{strategy.order.alert_message}}`
   → notificación en la app del móvil y sonido. Caducidad: «abierta».
4. Comprueba que el Probador de estrategias coincide con `laboratorio/reports/ruido_stop50_operaciones_oct_dic_2026.csv`
   (versión sin objetivo; con objetivo habrá alguna salida antes en «Objetivo»).

## Rutina diaria (hora de Italia/España)
- **15:25** abre TradingView. Mira el panel: bandas activas.
- **16:00 → 21:30**, cada media hora puede llegar una alerta:
  - «COMPRA/VENTA 1 MNQ»: orden **a mercado** de 1 MNQ en Paper Trading con **stop 50 y objetivo 100** (orden con soporte).
  - «SALIR» / «SALIDA (stop u objetivo)» / «CERRAR 15:55 NY»: cierra si sigue abierta.
- **21:55** nada abierto. Apunta el día en el diario.
- Si un día no puedes estar, decídelo ANTES de las 15:30 y apúntalo como «no operado». Nunca a mitad de sesión por
  cómo va el día.

## Diario (`laboratorio/reports/diario_papel_ruido.csv`)
Una fila por operación: fecha, hora de la alerta, lado, precio de la señal (Probador), precio ejecutado, hora y precio
de salida, motivo (banda/media/stop/objetivo/cierre), resultado en $, deslizamiento en ticks, ¿seguí la regla? (sí/no),
notas. Cada viernes me lo pegas en el chat y lo comparo con el laboratorio (descargo la semana de NQ a Databento:
céntimos, te aviso antes).

## Criterios para pasar a APEX tras 4 semanas
1. ≥ 90 % de las señales del Probador coinciden con las del laboratorio (día, lado, hora).
2. Deslizamiento medio ≤ 2 ticks por lado (el que usa el backtest).
3. Disciplina ≥ 95 %: todas las alertas ejecutadas, ninguna operación fuera de las reglas.
4. El resultado del mes no cuenta (puede ser negativo); sí cuenta que la racha peor no supere lo esperado
   (más de 13 stops seguidos o más de −1.700 $ → revisión antes de seguir).

Si se cumplen: APEX 50K con 1 MNQ y el bloqueador ampliado a 16:00-22:00 (Italia/España) los días de mercado.
