# Cruce EMA + VWAP (parametrizable)

Cruce EMA + VWAP (petición del usuario). Rejilla FIJADA ANTES de mirar (24 variantes, velas de 5 min,
entradas 10:00-12:00 ET, máx. 3 operaciones/día, 1 MNQ, llenado a la apertura siguiente, 2 ticks/lado + 0,75 $/lado):
  EMA rápida/lenta ∈ {(9,21), (5,21), (9,34), (13,34)} × filtro VWAP ∈ {no, lado del VWAP, lado + pendiente}
  × salida ∈ {stop 1,5 ATR + objetivo 2R + cruce contrario, stop 1,5 ATR + cruce contrario sin objetivo}.
Criterio: PF > 1 en 2018-19, 2020-22 y 2023-24; walk-forward anclado 2020-2026 (cada año la variante de mejor PF
en los años anteriores) con PF > 1,10 fuera de muestra.

| variante                                       |   ops |   PF 18-19 |   PF 20-22 |   PF 23-24 |   PF 25-26 |   PF total |   neto $ |   acierto % | pasa desarrollo   |
|:-----------------------------------------------|------:|-----------:|-----------:|-----------:|-----------:|-----------:|---------:|------------:|:------------------|
| EMA 9/21 · sin VWAP · 2R                       |  1506 |       0.8  |       0.97 |       0.9  |       0.68 |       0.83 |   -13259 |        30.4 | ❌                 |
| EMA 9/21 · sin VWAP · sin objetivo             |  1499 |       0.82 |       1.04 |       0.91 |       0.71 |       0.87 |   -10729 |        28   | ❌                 |
| EMA 9/21 · lado VWAP · 2R                      |  1465 |       0.75 |       0.98 |       0.91 |       0.7  |       0.84 |   -12528 |        30.4 | ❌                 |
| EMA 9/21 · lado VWAP · sin objetivo            |  1460 |       0.73 |       1.04 |       0.92 |       0.74 |       0.87 |    -9928 |        28   | ❌                 |
| EMA 9/21 · lado+pendiente VWAP · 2R            |  1092 |       0.74 |       0.96 |       0.92 |       0.74 |       0.85 |    -8498 |        30   | ❌                 |
| EMA 9/21 · lado+pendiente VWAP · sin objetivo  |  1091 |       0.76 |       0.97 |       1.01 |       0.79 |       0.89 |    -6117 |        27.9 | ❌                 |
| EMA 5/21 · sin VWAP · 2R                       |  1827 |       0.86 |       0.94 |       0.93 |       0.85 |       0.9  |    -8729 |        30.1 | ❌                 |
| EMA 5/21 · sin VWAP · sin objetivo             |  1812 |       0.87 |       0.96 |       1    |       0.9  |       0.94 |    -5072 |        29   | ❌                 |
| EMA 5/21 · lado VWAP · 2R                      |  1764 |       0.84 |       0.94 |       0.95 |       0.81 |       0.89 |    -9190 |        30.2 | ❌                 |
| EMA 5/21 · lado VWAP · sin objetivo            |  1759 |       0.86 |       0.97 |       1.02 |       0.88 |       0.94 |    -5154 |        29   | ❌                 |
| EMA 5/21 · lado+pendiente VWAP · 2R            |  1179 |       0.82 |       1.01 |       1.04 |       0.87 |       0.95 |    -2748 |        29.9 | ❌                 |
| EMA 5/21 · lado+pendiente VWAP · sin objetivo  |  1179 |       0.87 |       0.97 |       1.06 |       0.98 |       0.98 |     -986 |        28.8 | ❌                 |
| EMA 9/34 · sin VWAP · 2R                       |  1198 |       0.79 |       1.13 |       0.9  |       0.85 |       0.94 |    -3576 |        31.8 | ❌                 |
| EMA 9/34 · sin VWAP · sin objetivo             |  1195 |       0.87 |       1.14 |       0.98 |       0.79 |       0.96 |    -2974 |        28.1 | ❌                 |
| EMA 9/34 · lado VWAP · 2R                      |  1160 |       0.71 |       1.13 |       0.91 |       0.84 |       0.93 |    -4221 |        31.6 | ❌                 |
| EMA 9/34 · lado VWAP · sin objetivo            |  1157 |       0.75 |       1.15 |       1    |       0.79 |       0.95 |    -3385 |        27.9 | ❌                 |
| EMA 9/34 · lado+pendiente VWAP · 2R            |   922 |       0.75 |       1.05 |       0.81 |       0.82 |       0.88 |    -5867 |        30.6 | ❌                 |
| EMA 9/34 · lado+pendiente VWAP · sin objetivo  |   921 |       0.79 |       1.07 |       0.94 |       0.78 |       0.91 |    -4762 |        26.8 | ❌                 |
| EMA 13/34 · sin VWAP · 2R                      |  1037 |       0.87 |       1.25 |       1.03 |       0.9  |       1.04 |     2138 |        33.5 | ❌                 |
| EMA 13/34 · sin VWAP · sin objetivo            |  1035 |       0.84 |       1.44 |       1.17 |       0.87 |       1.12 |     6866 |        29.5 | ❌                 |
| EMA 13/34 · lado VWAP · 2R                     |  1010 |       0.83 |       1.23 |       1    |       0.88 |       1.01 |      608 |        32.9 | ❌                 |
| EMA 13/34 · lado VWAP · sin objetivo           |  1009 |       0.83 |       1.43 |       1.15 |       0.86 |       1.1  |     6007 |        29.1 | ❌                 |
| EMA 13/34 · lado+pendiente VWAP · 2R           |   816 |       0.84 |       1.15 |       0.95 |       0.71 |       0.92 |    -3841 |        31.2 | ❌                 |
| EMA 13/34 · lado+pendiente VWAP · sin objetivo |   816 |       0.88 |       1.33 |       1.13 |       0.72 |       1.02 |     1122 |        27.7 | ❌                 |

## Walk-forward anclado

|   año | variante elegida                    |   PF entrenamiento |
|------:|:------------------------------------|-------------------:|
|  2020 | EMA 13/34 · sin VWAP · 2R           |              0.875 |
|  2021 | EMA 13/34 · sin VWAP · sin objetivo |              1.105 |
|  2022 | EMA 13/34 · sin VWAP · sin objetivo |              1.218 |
|  2023 | EMA 13/34 · sin VWAP · sin objetivo |              1.298 |
|  2024 | EMA 13/34 · sin VWAP · sin objetivo |              1.295 |
|  2025 | EMA 13/34 · sin VWAP · sin objetivo |              1.253 |
|  2026 | EMA 13/34 · sin VWAP · sin objetivo |              1.167 |

**Fuera de muestra 2020-2026: 812 ops, PF 1.120, neto +6445 $**

## Conclusión
- **Ninguna de las 24 variantes pasa**: todas pierden en 2018-19 (PF 0,71-0,88) y **todas pierden en 2025-26**
  (PF 0,68-0,98). PF global 0,83-1,12. El filtro VWAP no ayuda: con «lado + pendiente» baja el número de operaciones
  pero el PF sigue por debajo de 1 en la mayoría.
- El walk-forward sale PF 1,12 fuera de muestra (+6.445 $) solo porque elige EMA 13/34 sin VWAP, que fue muy buena en
  2020-2022 (PF 1,44) y ya pierde en 2025-26 (0,87): rendimiento que se agota, no una ventaja estable.
- Coincide con el laboratorio (EMA 9/21 PF 0,98; VWAP + EMA 9 + RSI negativo). Se descarta. El módulo queda disponible
  y parametrizable para probar otras ideas.
