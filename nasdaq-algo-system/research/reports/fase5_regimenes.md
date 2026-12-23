# Fase 5 · regímenes 10:00-12:00 ET (velas de 5 min)
Sesiones clasificadas: 2173

| direccion         |   % velas |
|:------------------|----------:|
| RANGO             |      55.7 |
| TENDENCIA_ALCISTA |      24.5 |
| TENDENCIA_BAJISTA |      19.8 |

| vol        |   % velas |
|:-----------|----------:|
| VOL_NORMAL |      57.6 |
| VOL_BAJA   |      21.3 |
| VOL_ALTA   |      21.1 |

INESTABLE: 12.9 % · NO_TRADE: 12.9 %

|   año |   RANGO |   TENDENCIA_ALCISTA |   TENDENCIA_BAJISTA |
|------:|--------:|--------------------:|--------------------:|
|  2018 |    55.9 |                24.6 |                19.5 |
|  2019 |    57.8 |                25.1 |                17.1 |
|  2020 |    58.4 |                26.2 |                15.4 |
|  2021 |    54.7 |                25.7 |                19.6 |
|  2022 |    51.9 |                21.4 |                26.6 |
|  2023 |    55.4 |                24.8 |                19.8 |
|  2024 |    57.3 |                24   |                18.7 |
|  2025 |    58.5 |                22.7 |                18.8 |
|  2026 |    51.6 |                25.8 |                22.6 |

## Notas de la fase 5
- `src/strategies/vwap.py`: VWAP de contexto (σ, distancia en σ, pendiente, aceptación por N cierres, recuperación,
  rechazo) y dos interpretaciones separadas (tendencia / reversión) para probarlas por separado en la fase 7.
- `src/regime/classifier.py` + `features.py`: reglas sin información futura; EMA/ADX continuos que se reinician en
  cada cambio de contrato; percentiles y medianas solo con las 60 sesiones anteriores (mínimo 20).
- 5 pruebas nuevas (30 en total), incluidas pruebas de causalidad.
- Coherente con el mercado: 2022 (año bajista) tiene más velas de tendencia bajista (26,6 %) que alcista (21,4 %).
- INESTABLE marca el 12,9 % de las velas con los umbrales por defecto (×4 la mediana o volumen relativo > 3 y 3 velas
  de enfriamiento): parece alto; se revisará en la fase 7 con datos de desarrollo, sin mirar la prueba.
