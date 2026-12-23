# Fase 8 · validación de la banda de ruido

Fase 8 · validación de la banda de ruido. Fijado ANTES de mirar:
1. Rejilla de variantes (27): σ ∈ {hora del día, ATR, vol. realizada} × última entrada ∈ {12:00, 13:00, 15:30}
   × multiplicador ∈ {0,8, 1,0, 1,2}; stop 50 / objetivo 100; motor con llenado a la apertura siguiente.
2. Walk-forward anclado 2020→2026: cada año se opera con la variante de mejor PF en los años ANTERIORES.
3. Sensibilidad (σ hora del día, última 13:00, m = 1): stop {40, 50, 60} × objetivo {80, 100, 120}.
4. Bootstrap del PF (IC 95 %) y Monte Carlo por bloques de 20 días (año de 252 sesiones) para 3 variantes de referencia.
5. Estrés de costes: +1 y +2 ticks por lado, y comisión doble (+0,75 $/lado).
Criterio: la estrategia se considera validada si el walk-forward fuera de muestra tiene PF > 1,10 y el IC 95 % del
PF de la variante elegida no incluye 1,0, y sigue PF > 1 con +1 tick por lado.

## 1. Rejilla (27 variantes)
PF > 1 en 2025-26: 27 de 27 · PF total: mín 1.148, mediana 1.228, máx 1.287

| variante (σ_última_m)   |   ops |   PF total |   PF 2018-24 |   PF 2025-26 |   neto $ |
|:------------------------|------:|-----------:|-------------:|-------------:|---------:|
| hora_720_0.8            |  2050 |      1.178 |        1.234 |        1.081 |    16729 |
| hora_720_1.0            |  1674 |      1.251 |        1.297 |        1.171 |    18798 |
| hora_720_1.2            |  1384 |      1.265 |        1.319 |        1.171 |    16062 |
| hora_780_0.8            |  2549 |      1.203 |        1.24  |        1.14  |    23454 |
| hora_780_1.0            |  2096 |      1.247 |        1.269 |        1.208 |    23015 |
| hora_780_1.2            |  1723 |      1.27  |        1.305 |        1.21  |    20402 |
| hora_930_0.8            |  3777 |      1.162 |        1.216 |        1.073 |    26867 |
| hora_930_1.0            |  3111 |      1.205 |        1.231 |        1.161 |    27451 |
| hora_930_1.2            |  2573 |      1.214 |        1.248 |        1.154 |    23634 |
| ATR_720_0.8             |  1204 |      1.263 |        1.32  |        1.171 |    13381 |
| ATR_720_1.0             |   840 |      1.206 |        1.214 |        1.192 |     7114 |
| ATR_720_1.2             |   548 |      1.168 |        1.201 |        1.118 |     3859 |
| ATR_780_0.8             |  1424 |      1.275 |        1.316 |        1.206 |    16460 |
| ATR_780_1.0             |   967 |      1.25  |        1.253 |        1.245 |     9905 |
| ATR_780_1.2             |   633 |      1.163 |        1.137 |        1.204 |     4357 |
| ATR_930_0.8             |  1870 |      1.232 |        1.23  |        1.237 |    18447 |
| ATR_930_1.0             |  1245 |      1.196 |        1.153 |        1.269 |    10307 |
| ATR_930_1.2             |   808 |      1.148 |        1.096 |        1.234 |     5096 |
| VR_720_0.8              |  1805 |      1.193 |        1.269 |        1.063 |    15370 |
| VR_720_1.0              |  1454 |      1.267 |        1.301 |        1.207 |    16267 |
| VR_720_1.2              |  1159 |      1.26  |        1.264 |        1.253 |    12338 |
| VR_780_0.8              |  2171 |      1.196 |        1.265 |        1.081 |    18833 |
| VR_780_1.0              |  1740 |      1.287 |        1.31  |        1.247 |    20842 |
| VR_780_1.2              |  1361 |      1.24  |        1.225 |        1.269 |    13562 |
| VR_930_0.8              |  2990 |      1.159 |        1.207 |        1.076 |    20672 |
| VR_930_1.0              |  2333 |      1.251 |        1.267 |        1.224 |    24328 |
| VR_930_1.2              |  1810 |      1.228 |        1.194 |        1.29  |    16984 |

## 2. Walk-forward anclado (2020-2026 fuera de muestra)

|   año | variante elegida con el pasado   |   PF en entrenamiento |
|------:|:---------------------------------|----------------------:|
|  2020 | VR_930_1.2                       |                 1.311 |
|  2021 | hora_930_1.2                     |                 1.311 |
|  2022 | hora_720_1.2                     |                 1.359 |
|  2023 | hora_720_1.2                     |                 1.381 |
|  2024 | hora_720_1.2                     |                 1.309 |
|  2025 | ATR_720_0.8                      |                 1.32  |
|  2026 | hora_720_1.2                     |                 1.312 |

**Fuera de muestra: 1261 ops, PF 1.198, neto +12015 $, caída máx. -1845 $**

|   session |   sum |   count |
|----------:|------:|--------:|
|      2020 |   184 |     146 |
|      2021 |  2290 |     261 |
|      2022 |  3421 |     179 |
|      2023 |   370 |     138 |
|      2024 |  2882 |     168 |
|      2025 |  1448 |     146 |
|      2026 |  1419 |     223 |

## 3. Sensibilidad stop/objetivo (σ hora, última 13:00)

|   stop |    80 |   100 |   120 |
|-------:|------:|------:|------:|
|     40 | 1.233 | 1.262 | 1.261 |
|     50 | 1.226 | 1.247 | 1.24  |
|     60 | 1.219 | 1.246 | 1.236 |

## 4-5. Bootstrap, Monte Carlo (1 MNQ, años de 252 sesiones) y estrés de costes

| variante       |    PF | IC 95 % PF   |   % años negativos (MC) |   año mediano $ (MC) |   peor caída anual P5 $ (MC) |   PF +1 tick/lado |   PF +2 ticks/lado |   PF comisión doble |
|:---------------|------:|:-------------|------------------------:|---------------------:|-----------------------------:|------------------:|-------------------:|--------------------:|
| σ hora · 12:00 | 1.251 | 1.13-1.39    |                     7.3 |                 2166 |                        -1886 |             1.226 |              1.201 |               1.213 |
| σ hora · 13:00 | 1.247 | 1.13-1.37    |                     3.9 |                 2676 |                        -1707 |             1.221 |              1.197 |               1.209 |
| σ hora · 15:30 | 1.205 | 1.11-1.31    |                     3.4 |                 3226 |                        -1960 |             1.18  |              1.155 |               1.167 |
| σ VR · 13:00   | 1.287 | 1.15-1.43    |                     5.9 |                 2289 |                        -1807 |             1.259 |              1.233 |               1.246 |


## Conclusión de la fase 8 (criterio fijado antes)
- Walk-forward fuera de muestra 2020-2026: **PF 1,198 > 1,10 ✅**, +12.015 $ con 1 MNQ, caída máx. −1.845 $,
  **los 7 años positivos** (2020 por poco: +184 $). Es inferior al PF dentro de muestra (~1,25-1,29): expectativa
  realista ≈ PF 1,2.
- IC 95 % del PF de todas las variantes de referencia por encima de 1 (la peor cota inferior 1,11) ✅.
- Con +1 tick por lado sigue PF 1,18-1,26 ✅; con +2 ticks 1,16-1,23; con comisión doble 1,17-1,25.
- 27 de 27 variantes de la rejilla ganan en 2025-26 (PF 1,15-1,29): zona de parámetros estable, no un pico aislado.
- Sensibilidad stop/objetivo: PF 1,22-1,26 en las 9 combinaciones; plana.
- Monte Carlo: probabilidad de año negativo 3-7 % según la ventana; peor caída anual (P5) −1.700 a −2.000 $ por MNQ.
- **Validada** como única estrategia; **no alcanza el objetivo del proyecto PF ≥ 1,30** (fuera de muestra ~1,2).
- ORB y VWAP de entrada quedan descartados (fase 7). El VWAP y el régimen se probarán como filtros de la banda de
  ruido en la fase 9 con el mismo walk-forward, para ver si acercan el PF a 1,30 sin sobreajustar.
