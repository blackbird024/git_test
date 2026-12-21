# git_test

## smc_bear: estrategia SMC bajista H4 (dirección) / M15 (entrada)

Motor de señales, backtest y paper trading **simulado** (no envía órdenes reales)
para una estrategia SMC solo bajista:

1. **H4**: estructura, BOS bajista, alto válido, IDM, POI y zona premium (opcional).
2. **Evento habilitante H4**: barrido del IDM, toque del POI o mitigación del POI (o una secuencia de ellos).
3. **M15**: solo tras el evento, busca una confirmación bajista y genera una entrada corta simulada.

Python ≥ 3.10, solo biblioteca estándar. `pytest` solo para las pruebas.

- `docs/REGLAS.md`: reglas confirmadas, decisiones provisionales y **parámetros pendientes**.
- `docs/LIMITACIONES.md`: informe de limitaciones.

### Estructura

```
smc_bear/
  config.py   validación: sin valores por defecto de estrategia/riesgo
  data.py     carga CSV + remuestreo incremental M15→H4
  swings.py   swings fractales con hora de confirmación
  h4.py       análisis H4 (estructura, alto válido, IDM, POI, premium, invalidación)
  events.py   evento(s) habilitante(s)
  engine.py   módulo de señales (SignalState por vela M15)
  broker.py   bróker simulado (solo SHORT), SL/TP/riesgo/costes
  journal.py  registros JSONL/CSV + alertas locales
  verify.py   verificación independiente de invariantes
  report.py   resumen (con aviso de no garantía)
  runner.py   modos backtest / paper
  cli.py      línea de comandos
config.example.json        plantilla con TODOS los parámetros en null
tests/fixtures/config_test.json  valores SOLO para pruebas (no son recomendaciones)
```

### Uso

1. Copia la plantilla y define cada parámetro (ver `docs/REGLAS.md`):

```bash
cp config.example.json mi_config.json
```

```bash
python -m smc_bear validate --config mi_config.json
```

2. Datos: CSV con columnas `timestamp,open,high,low,close[,volume]` (ISO 8601 o epoch). Para probar sin datos reales:

```bash
python -m smc_bear sample-data --out datos_sinteticos_m15.csv --bars 20000 --seed 7
```

3. Backtest:

```bash
python -m smc_bear backtest --config mi_config.json --m15 datos_m15.csv --out resultados/
```

Si `data.h4_source` es `file`, añade `--h4 datos_h4.csv`.

4. Paper trading (simulado). Reproduce el CSV y, con `--follow`, espera nuevas filas:

```bash
python -m smc_bear paper --config mi_config.json --m15 datos_m15.csv --out paper/ --follow --poll-seconds 60
```

### Salidas (`--out`)

| Fichero | Contenido |
|---|---|
| `signals.jsonl` | `SignalState`: estado H4, evento H4, estado M15, acción, motivo y marcas de tiempo (por cambio de estado, o por vela con `logging.signal_log_mode=every_bar`) |
| `h4.jsonl` | rupturas, setups creados (con alto válido, IDM, POI, premium), invalidaciones |
| `events.jsonl` | H4 listo, eventos habilitantes, habilitación de M15 |
| `entries.jsonl` | señales de entrada con todo su contexto |
| `discards.jsonl` | motivos de descarte (código + detalle) |
| `orders.jsonl` / `trades.csv` | órdenes y operaciones simuladas |
| `alerts.jsonl` | alertas locales |
| `summary.json` / `report.md` | métricas + verificación de invariantes + aviso |

### Pruebas

```bash
python -m pytest -q
```

Cubren:
- valores exactos del análisis H4 en un escenario construido a mano;
- bloqueo cuando falta un componente obligatorio, cuando no hay evento o cuando H4 no es bajista;
- invariantes en datos sintéticos: M15 nunca entra antes del evento H4 y siempre en corto con H4 bajista (recalculado de forma independiente);
- ausencia de sesgo de anticipación;
- bróker simulado (gaps, costes, política SL/TP, dimensionamiento).

> Los resultados de backtest no son garantía de rentabilidad futura.
