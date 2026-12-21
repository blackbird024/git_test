# Informe de limitaciones

> Ningún resultado de backtest o paper trading de este proyecto constituye una
> garantía, una predicción ni una evidencia suficiente de rentabilidad futura.

## Datos
- **El repositorio no contiene datos de mercado.** Las pruebas usan series **sintéticas** (paseo aleatorio con regímenes, `smc_bear/sample.py`) y un escenario construido a mano. Sirven para comprobar la lógica y los invariantes, no para evaluar la estrategia.
- Las marcas de tiempo sin zona horaria se usan tal cual. M15 y H4 deben estar en la misma zona horaria.
- No hay detección automática de festivos ni de sesiones. Las velas H4 remuestreadas con huecos se marcan como incompletas pero se usan igualmente.

## Modelo de ejecución
- **Resolución M15 sin datos intravela:**
  - Si SL y TP caen en la misma vela, el resultado depende de la política configurada, no de lo que ocurrió realmente.
  - En la vela de relleno de una orden límite no se conoce el orden entre el relleno y el TP o SL.
- El spread es fijo y el slippage constante. No se modelan liquidez, rechazos, requotes ni swaps o financiación nocturna.
- Las posiciones abiertas al final de los datos se cierran artificialmente (`FIN_DE_DATOS`).

## Lógica SMC
- SMC es una metodología en parte discrecional. Las definiciones mecánicas implementadas son una de varias interpretaciones posibles: consulta `docs/REGLAS.md`, secciones B y C. Dos analistas pueden marcar BOS, IDM y POI distintos sobre el mismo gráfico.
- El fractal confirma los swings con un retraso de `right` velas. Es intencionado (evita mirar al futuro), pero retrasa la detección respecto al análisis visual.
- Solo hay un setup H4 activo a la vez (el último BOS bajista).
- El único tipo de confirmación M15 implementado es la ruptura bajista de un swing low.

## Pruebas
- Las pruebas «históricas» verifican invariantes sobre 25 combinaciones (5 variantes de configuración × 5 semillas) de datos sintéticos:
  - entrada nunca antes del evento;
  - siempre SHORT;
  - H4 bajista y listo, recalculado de forma independiente;
  - sin sesgo de anticipación (truncar los datos no cambia las señales anteriores).
- `verify.py` recalcula H4 con el mismo código de análisis (`H4Analyzer`). Detecta errores de orquestación y de uso del tiempo, pero no errores conceptuales en las definiciones de H4.
- No hay pruebas de rendimiento con años de datos tick a tick ni contra un bróker real.

## Operativa
- El modo paper lee un CSV y, con `--follow`, sondea nuevas filas. **No descarga datos**: otro proceso debe actualizar el fichero.
- No existe ningún módulo de envío de órdenes reales. Conectarlo a un bróker requeriría desarrollo, revisión y autorización explícitos.
- Optimizar parámetros sobre el mismo histórico produce sobreajuste. Usa validación fuera de muestra o walk-forward antes de sacar conclusiones.
