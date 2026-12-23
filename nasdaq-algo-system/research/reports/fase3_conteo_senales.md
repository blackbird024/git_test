# Fase 3 · señales ORB generadas (sin resultados)

Sesiones RTH completas: 2197

| variante   | entrada   |   señales |   % días con señal |   % largos |
|:-----------|:----------|----------:|-------------------:|-----------:|
| ORB 5m     | immediate |      2194 |               99.9 |       52.3 |
| ORB 5m     | retest    |      1258 |               57.3 |       52.2 |
| ORB 15m    | immediate |      2156 |               98.1 |       51.8 |
| ORB 15m    | retest    |      1295 |               58.9 |       52.8 |
| ORB 30m    | immediate |      2005 |               91.3 |       53.6 |
| ORB 30m    | retest    |      1173 |               53.4 |       54.6 |

## Notas de la fase 3
- Indicadores causales en `src/indicators/core.py`: EMA, RMA (Wilder), ATR, ADX/DI, VWAP de sesión con σ ponderada,
  pendiente, volumen relativo (misma barra, 20 sesiones ANTERIORES) y fuerza de vela. Probados (incluida causalidad).
- ORB en `src/strategies/orb.py`: rango 5/15/30 min, ruptura por cierre de vela de 1 o 5 min, entrada inmediata o con
  retesteo (toque del borde y nuevo cierre fuera en ≤ 6 velas; se anula si cierra al otro lado), stop rango/mitad/ATR,
  objetivo en R, última entrada 12:00 ET, contexto en la señal (fuerza, volumen relativo, VWAP en σ, pendiente, sesgo EMA).
- En este conteo las EMA 20/50 «de 5 min» se aproximan con EMA 100/250 de 1 min; el motor de la fase 6 usará velas de 5 min.
- Sesiones usadas: 2.197 con ≥ 380 minutos RTH (fuera vencimientos trimestrales y medias jornadas).
- **Aún no hay resultados de beneficio**: llegan con el motor de backtest (fase 6) y la validación (fases 7-8).
