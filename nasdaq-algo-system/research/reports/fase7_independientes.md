# Fase 7 · estrategias por separado (NQ 2018-2026, 1 MNQ, costes y llenado a la apertura siguiente)

Fase 7 · pruebas INDEPENDIENTES por estrategia. Fijado ANTES de mirar resultados (no se cambia después):
- Motor: llenado a la apertura siguiente, 2 ticks/lado (también en objetivo) + 0,75 $/lado, 1 MNQ, cierre 15:55 ET.
- ORB: rango 5/15/30 min × entrada inmediata/retesteo × (stop en el otro lado / en la mitad), objetivo 2R,
  ruptura con vela de 5 min, última entrada 12:00 ET, 1 señal por día.
- Banda de ruido: σ por hora del día / ATR / volatilidad realizada, m = 1, stop 50 / objetivo 100, salida por
  banda/media, última entrada 12:00 (ventana pedida), 13:00 y 15:30 (original).
- VWAP como entrada: tendencia (cambio de aceptación con pendiente) 50/100 y reversión (> 2σ, objetivo el VWAP,
  stop 50), última entrada 12:00.
Periodos: 2018-19 · 2020-22 · 2023-24 (desarrollo) · 2025-26 (prueba). Criterio previo: PF > 1 en los tres
periodos de desarrollo para pasar a la fase 8; PF ≥ 1,30 global es el objetivo del proyecto.

| variante                            |   PF 18-19 |   PF 20-22 |   PF 23-24 |   PF 25-26 (prueba) |   PF total |   ops |   neto $ |   caída máx $ |   acierto % |   Sharpe |   racha | pasa desarrollo   |
|:------------------------------------|-----------:|-----------:|-----------:|--------------------:|-----------:|------:|---------:|--------------:|------------:|---------:|--------:|:------------------|
| ORB 5m inmediata stop rango         |       0.94 |       1    |       1    |                0.99 |       0.99 |  2194 |    -1587 |         -9533 |        38.8 |    -0.04 |      13 | ❌                 |
| ORB 5m inmediata stop mitad         |       0.9  |       0.97 |       0.96 |                0.94 |       0.95 |  2194 |    -6254 |         -6860 |        34.9 |    -0.32 |      16 | ❌                 |
| ORB 5m retesteo stop rango          |       0.89 |       0.97 |       1.21 |                0.84 |       0.96 |  1258 |    -3888 |        -10974 |        39   |    -0.16 |      10 | ❌                 |
| ORB 5m retesteo stop mitad          |       0.89 |       0.86 |       1.16 |                0.88 |       0.93 |  1258 |    -5030 |         -6664 |        34.9 |    -0.32 |      12 | ❌                 |
| ORB 15m inmediata stop rango        |       0.96 |       1.11 |       1.12 |                1.03 |       1.07 |  2156 |    13154 |        -10588 |        45.5 |     0.42 |      10 | ❌                 |
| ORB 15m inmediata stop mitad        |       0.86 |       1.04 |       0.97 |                1.06 |       1.02 |  2156 |     2136 |         -5832 |        37.4 |     0.08 |      17 | ❌                 |
| ORB 15m retesteo stop rango         |       0.78 |       1.16 |       1.32 |                1.04 |       1.11 |  1295 |    11810 |         -8120 |        45.5 |     0.48 |      10 | ❌                 |
| ORB 15m retesteo stop mitad         |       0.92 |       1.05 |       1.19 |                0.92 |       1.02 |  1295 |     1731 |         -6395 |        37.8 |     0.08 |      10 | ❌                 |
| ORB 30m inmediata stop rango        |       0.95 |       1.03 |       1.09 |                1.02 |       1.03 |  2005 |     5732 |         -7062 |        48.4 |     0.19 |       9 | ❌                 |
| ORB 30m inmediata stop mitad        |       0.8  |       1.02 |       1.02 |                0.97 |       0.98 |  2005 |    -3061 |         -7493 |        39.4 |    -0.12 |      10 | ❌                 |
| ORB 30m retesteo stop rango         |       0.85 |       1.05 |       1.17 |                0.98 |       1.03 |  1173 |     3345 |         -7620 |        48.1 |     0.14 |       9 | ❌                 |
| ORB 30m retesteo stop mitad         |       0.9  |       1    |       1.1  |                1.03 |       1.03 |  1173 |     2102 |         -5343 |        40.5 |     0.12 |      10 | ❌                 |
| Ruido σ hora del día última 12:00   |       1.28 |       1.31 |       1.28 |                1.17 |       1.25 |  1674 |    18798 |         -2361 |        38.7 |     1.32 |      10 | ✅                 |
| Ruido σ hora del día última 13:00   |       1.3  |       1.25 |       1.28 |                1.21 |       1.25 |  2096 |    23015 |         -1996 |        38.7 |     1.42 |      11 | ✅                 |
| Ruido σ hora del día última 15:30   |       1.29 |       1.25 |       1.19 |                1.16 |       1.21 |  3111 |    27451 |         -1783 |        39.9 |     1.45 |      13 | ✅                 |
| Ruido σ ATR última 12:00            |       1.02 |       1.22 |       1.28 |                1.19 |       1.21 |   840 |     7114 |         -2404 |        38.9 |     0.75 |      10 | ✅                 |
| Ruido σ ATR última 13:00            |       1.04 |       1.24 |       1.36 |                1.24 |       1.25 |   967 |     9905 |         -1933 |        39.8 |     0.94 |      11 | ✅                 |
| Ruido σ ATR última 15:30            |       1.28 |       1.09 |       1.19 |                1.27 |       1.2  |  1245 |    10307 |         -1594 |        39.8 |     0.86 |      15 | ✅                 |
| Ruido σ vol. realizada última 12:00 |       1.1  |       1.35 |       1.32 |                1.21 |       1.27 |  1454 |    16267 |         -3046 |        39.5 |     1.24 |      18 | ✅                 |
| Ruido σ vol. realizada última 13:00 |       1.13 |       1.3  |       1.4  |                1.25 |       1.29 |  1740 |    20842 |         -3038 |        39.8 |     1.45 |      10 | ✅                 |
| Ruido σ vol. realizada última 15:30 |       1.25 |       1.26 |       1.28 |                1.22 |       1.25 |  2333 |    24328 |         -3284 |        40.7 |     1.46 |      14 | ✅                 |
| VWAP tendencia 50/100               |       0.9  |       1.08 |       0.9  |                1.01 |       0.99 |  1719 |     -947 |         -4896 |        38.6 |    -0.06 |      15 | ❌                 |
| VWAP reversión 2σ                   |       0.81 |       0.88 |       0.91 |                0.93 |       0.9  |  5515 |   -24125 |        -29910 |        56.9 |    -1.13 |      12 | ❌                 |

## Conclusión de la fase 7
- **ORB (12 variantes): ninguna pasa.** PF global 0,95-1,11; todas pierden en 2018-19; caídas de −5.300 a −11.000 $.
  Las mejores (15 min, stop en el otro lado) ganan en 2020-24 pero no en 2018-19 y casi nada en 2025-26.
- **VWAP como entrada: falla** (tendencia PF 0,99; reversión 2σ PF 0,90, −24.125 $). Se queda solo como filtro.
- **Banda de ruido: las 9 variantes pasan desarrollo y ganan en la prueba 2025-26** (PF 1,16-1,27). Con σ por hora del
  día, la ventana pedida (última entrada 12:00) da PF 1,25, +18.798 $, caída −2.361 $; hasta 13:00 PF 1,25, +23.015 $,
  caída −1.996 $. Los métodos ATR y volatilidad realizada también funcionan: la ventaja no depende de cómo se mida σ.
- Ninguna variante alcanza el objetivo PF ≥ 1,30 global; la más cercana: vol. realizada hasta 13:00 (PF 1,29).
- Pasan a la fase 8 (walk-forward, sensibilidad, Monte Carlo, estrés de costes): las 9 variantes de banda de ruido.
