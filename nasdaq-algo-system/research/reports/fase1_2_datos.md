# Fases 1 y 2 · Inspección del entorno y capa de datos (23-dic-2026)

## Entorno
- Python 3.13.18. Instalados: pandas 3.0.5, numpy 2.5.3, pyarrow 27, pydantic 2.13, pytest 9.1, PyYAML 6, databento 0.94, exchange_calendars 4.13.
- Faltan (se instalarán en su fase): polars, scipy, streamlit, plotly, sqlalchemy, vectorbt, pandas-ta.
- Sin credenciales de bróker. Databento: clave disponible en el entorno; **no se compra nada sin permiso del usuario**.

## Datos disponibles (solo lectura, `../alpaca/.lab_cache/`)
| Fichero | Contenido | Periodo | Filas |
|---|---|---|---|
| databento_nq_1m_2018_2024.pkl | NQ.c.0 1 min | 2018-01-01 → 2024-09-30 | 2.353.165 |
| databento_glbx_1m.pkl (filtrado NQ.c.0) | NQ.c.0 1 min | 2024-10-01 → 2026-12-22 | 780.427 |
| databento_es_1m_2018_2026.pkl | ES.c.0 1 min | 2018-01-01 → 2026-12-22 | 3.142.052 |
| databento_nq_1d_2010_2026.pkl | NQ diario | 2010-06-07 → 2026-12-22 | 5.134 |

- **No hay MNQ propio**: MNQ y NQ siguen el mismo índice; se usa NQ y se valora con las especificaciones de MNQ (2 $/pt).
- **2015-2017 no está disponible en 1 min** (NQ 2010-06 → 2018-01 costaría 8,67 $ en Databento; pendiente de permiso).
  Periodos de evaluación posibles: 2018-2019, 2020-2022, 2023-2024, 2025-2026.
- No hay datos de ticks: cuando stop y objetivo se tocan en la misma vela de 1 min se supone **primero el stop** (conservador).

## Validación (`python main.py validate --symbol NQ`)
- 3.133.592 velas, sin solapes entre ficheros, **0 duplicados, 0 OHLC incoherentes, 0 precios ≤ 0, 0 NaN**, zona UTC.
- 2.256 sesiones XNYS (medias jornadas y cambios de hora incluidos): 2.212 completas.
- **36 sesiones sin datos de horario regular: todas son días de vencimiento trimestral** (3.er viernes de mar/jun/sep/dic;
  2026-06-18 por el festivo del 19). El continuo NQ.c.0 sigue al contrato que vence, que deja de negociar en la apertura.
  Esas sesiones se excluyen (los backtests del laboratorio también las excluían). Arreglo posible: construir el continuo
  con el contrato siguiente en esos días (requiere datos por contrato).
- 8 sesiones con 1-14 minutos sin operaciones (58 minutos en total): no se rellenan.
- 36 cambios de contrato; salto medio de precio en el cambio 225 pts. **Precios sin ajustar**: las estrategias intradía se
  anclan a la sesión y no cruzan el cambio; cualquier indicador de varios días debe cortar en el cambio o usar una serie ajustada.

## Hallazgos previos relevantes (laboratorio, `laboratorio/reports/DIARIO_EXPERIMENTOS.md`)
- ORB 5/15/30 min (inmediato y con retesteo, con filtros): no supera la validación fuera de muestra.
- VWAP como entrada (tendencia y reversión ±2σ): negativo (PF 0,90-0,95).
- Zona de ruido (Zarattini, Aziz, Barbon 2024): única con ventaja estable 2018-2026 (PF ~1,22-1,30).
- La ventana 09:30-12:00 pedida es más corta que la del sistema validado (hasta 13:00-15:30); se medirá igualmente.

## Hoja de ruta
3. Indicadores (ATR, VWAP y bandas, EMA, ADX, volumen relativo) + ORB modular.  4. Banda de ruido modular.
5. VWAP de contexto + clasificador de régimen sin información futura.  6. Motor de backtest por eventos (1 min, costes, stop primero).
7. Pruebas independientes por estrategia y periodo.  8. Walk-forward, sensibilidad, Monte Carlo, bootstrap, estrés de costes.
9. Señales + gestión de riesgo (incl. reglas de props configurables).  10. Panel Streamlit + Telegram.  11. Papel.  12. Bróker.
