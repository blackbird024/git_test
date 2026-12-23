# Fase 9 · filtros sobre la banda de ruido

Fase 9 · VWAP y régimen como FILTROS de la banda de ruido (σ hora, última 13:00, m = 1, 50/100, apertura siguiente).
Fijado antes: un filtro se adopta solo si mejora el PF frente a la base en 2018-22 Y en 2023-24 sin perder más del
40 % de las operaciones; después se mira 2025-26 una vez. Filtros: vwap, regimen_no_trade, regimen_contra, vol_baja,
regimen_a_favor.

| filtro           |   ops |   PF 2018-22 |   PF 2023-24 |   PF 2025-26 |   neto $ | criterio   |
|:-----------------|------:|-------------:|-------------:|-------------:|---------:|:-----------|
| sin filtro       |  2079 |        1.215 |        1.291 |        1.211 |    21565 | —          |
| vwap             |  1643 |        1.148 |        1.26  |        1.265 |    16078 | ❌          |
| regimen_no_trade |  1449 |        1.212 |        1.324 |        1.192 |    14246 | ❌          |
| regimen_contra   |  2079 |        1.215 |        1.291 |        1.211 |    21565 | ❌          |
| vol_baja         |  1947 |        1.227 |        1.281 |        1.231 |    21392 | ❌          |
| regimen_a_favor  |  1427 |        1.157 |        1.338 |        1.229 |    14525 | ❌          |

## Conclusión de la fase 9
- **Ningún filtro cumple el criterio fijado antes** (mejorar en 2018-22 y en 2023-24): el VWAP empeora 2018-22
  (1,148 vs 1,215); saltar INESTABLE/NO_TRADE mejora 2023-24 pero no 2018-22 y quita el 30 % de las operaciones;
  «solo con tendencia a favor» empeora 2018-22. «No entrar contra la tendencia» no bloquea nada (la banda ya implica
  dirección). **La banda de ruido se queda sin filtro.**
- Aviso de sesgo: en 2025-26 las entradas en régimen RANGO tienen PF 0,80 (132 ops) frente a 1,23-1,40 en tendencia,
  pero el filtro equivalente falló en desarrollo; adoptarlo ahora sería elegir mirando la prueba. Se vigilará en papel.
- `src/risk/manager.py`: tamaño con especificaciones de MNQ/NQ y costes, stop válido, límites diarios (pérdida %,
  operaciones, pérdidas seguidas → apagado del día) y reglas de prop configurables (trailing intradía / al cierre /
  estático, bloqueo del umbral, límite diario, objetivo, consistencia). El tamaño nunca supera el margen hasta el umbral.
- `src/signals/generator.py`: señal con instrumento, hora NY, dirección, estrategia, entrada, SL, TP, R/R, régimen,
  confirmaciones, invalidación, contratos, riesgo en $ y calidad = histórico FUERA DE MUESTRA por régimen (no un
  porcentaje inventado). Valida el stop; si no es válido → NO TRADE. Texto de alerta listo para Telegram.
- 10 pruebas nuevas (47 en total). Ejemplo de punta a punta: `research/reports/fase9_senales.md`.
