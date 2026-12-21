# Reglas de la estrategia SMC bajista H4/M15

Este documento separa **(A) reglas confirmadas** por el enunciado, **(B) decisiones
de implementación provisionales** (mecánicas que el código necesita para funcionar
y que deben ser revisadas) y **(C) parámetros pendientes de definición** (no tienen
valor por defecto: el motor no se ejecuta hasta que los defines en el JSON).

---

## A. Reglas confirmadas (del enunciado)

| # | Regla | Dónde se aplica |
|---|-------|-----------------|
| A1 | H4 define la dirección; M15 solo busca la entrada. | `h4.py`, `engine.py` |
| A2 | Solo operaciones **bajistas** (SHORT). M15 nunca cambia la dirección de H4. | `engine._build_signal`, `SimBroker.submit` (rechaza LONG), `verify.py` |
| A3 | En H4 se registran estructura, alto válido ligado al BOS, IDM, POI y zona de incentivo (si se usa). | `H4Setup`, `h4.jsonl` |
| A4 | Sin señal si falta cualquier componente H4 marcado como obligatorio. | `H4Analyzer.status` → `H4_FALTAN_COMPONENTES` |
| A5 | Esperar el evento seleccionado (toma de liquidez / llegada / mitigación de POI H4). | `EventTracker` |
| A6 | M15 solo se analiza **después** del evento habilitante. | `engine._m15_step` (solo velas con `open_time >= event_time`) |
| A7 | Confirmación, entrada, SL, TP y riesgo son configurables, sin valores asumidos. | `config.py` (todo `null` en la plantilla) |
| A8 | Si H4 no está listo o no hay evento: no hay entrada y se registra el motivo. | `signals.jsonl`, `discards.jsonl` |
| A9 | Solo backtest y paper trading; ninguna orden real. | `broker.py` (no hay conectores) |

## B. Decisiones de implementación provisionales (revisar)

Estas reglas mecánicas **no** venían en el enunciado. Las elegí por ser las más
conservadoras frente al sesgo de anticipación; dime si alguna no te vale.

1. **Swings = fractal izquierda/derecha.** Un swing solo existe cuando cierra la vela `right` posterior.
2. **Referencia de ruptura bajista H4:** el swing low confirmado más reciente que no se haya roto.
3. **Tendencia H4:** BEARISH si las últimas *k* rupturas son bajistas (*k* configurable). Una vela que rompe en ambos sentidos marca tendencia indefinida e invalida el setup.
4. **Inicio del tramo (leg)** = vela siguiente a la ruptura estructural anterior.
5. **Nuevo BOS bajista reemplaza el setup anterior**, y las órdenes pendientes de ese setup se cancelan.
6. **Fallback de la referencia alcista:** con `bullish_break_reference=valid_high`, si no hay alto válido se usa el swing high más reciente.
7. **El IDM debe estar por debajo del alto válido**; si no, se descarta.
8. **Los eventos solo se evalúan con H4 READY** y en velas que abren después de que el setup y sus componentes eran conocidos. En secuencias de varios eventos, cada evento debe ocurrir en una vela posterior a la del anterior (no se asume el orden dentro de una vela).
9. **Hora del evento = cierre de la vela donde se detecta.** M15 empieza en la vela que abre en ese instante o después.
10. **Una confirmación M15 descartada** (zona no encontrada, fuera de premium, límite de operaciones) **no cierra la ventana**: se sigue buscando hasta que expire.
11. **Invalidación H4** evaluada solo al cierre de velas H4.
12. **Ejecución simulada:**
    - Las entradas a mercado se ejecutan en la apertura de la siguiente M15.
    - Una límite de venta se rellena si `high >= límite`, al precio `max(límite, open)`.
    - Un gap que atraviesa SL/TP sale en la apertura.
    - SL y TP en la misma vela se resuelven según la política configurada; esa política también se aplica a la vela de relleno de una límite.
    - Los costes se aplican según `price_basis`: `bid` paga el spread completo al cerrar; `mid` paga la mitad al entrar y la mitad al salir.
    - El slippage se aplica a mercado, stops y gaps, no a las salidas por TP límite.
13. **Al final de los datos (backtest)**, las posiciones se cierran al último cierre con motivo `FIN_DE_DATOS`.
14. **Velas H4 remuestreadas incompletas** (huecos, fines de semana): se usan igualmente y se registra `H4_VELA_INCOMPLETA`.

## C. Parámetros pendientes de definición (sin valor por defecto)

`python -m smc_bear validate --config config.example.json` lista todos los parámetros que faltan. La tabla da la pregunta asociada a cada uno.

### Datos
| Parámetro | Pregunta | Opciones |
|---|---|---|
| `data.timestamp_refers_to` | ¿La marca de tiempo es la apertura o el cierre de la vela? | `open`, `close` |
| `data.h4_source` | ¿Se remuestrea H4 desde M15 o hay un fichero H4 del bróker? | `resample`, `file` |
| `data.h4_resample_offset_minutes` | ¿A qué hora empieza cada vela H4 de tu bróker? | 0–239 |

### Estructura H4
| Parámetro | Pregunta | Opciones |
|---|---|---|
| `h4.structure.swing_left/right` | ¿Cuántas velas a cada lado definen un swing H4? | entero ≥ 1 |
| `h4.structure.tie_rule` | ¿Cuentan los máximos o mínimos iguales? | `strict`, `non_strict` |
| `h4.structure.break_source` | ¿El BOS H4 se confirma por cierre o por mecha? | `close`, `wick` |
| `h4.structure.min_consecutive_bearish_breaks` | ¿Cuántas rupturas bajistas seguidas hacen que H4 sea bajista? (¿basta un CHOCH o hace falta un BOS posterior?) | entero ≥ 1 |
| `h4.structure.bullish_break_reference` | ¿Qué nivel roto al alza anula la tendencia bajista? | `most_recent_swing_high`, `valid_high` |
| `h4.required_components` | ¿Qué componentes son obligatorios? | `valid_high`, `idm`, `poi`, `premium_zone` |
| `h4.valid_high.method` | ¿Qué es el «alto válido» del BOS? | `highest_high_of_leg`, `last_swing_high_before_bos`, `highest_swing_high_of_leg` |
| `h4.idm.method` (+ fractal) | ¿Qué es el IDM? | `last_internal_swing_high_between_valid_high_and_bos`, `first_internal_swing_high_after_bos` |
| `h4.poi.type` (+ subopciones) | ¿El POI es un order block o un FVG, y con qué límites? | `order_block` (`high_low`/`open_high`, lookback), `fvg` (`first_in_leg`/`last_in_leg`) |
| `h4.incentive.*` | ¿Se usa premium/discount? ¿Con qué rango y qué fracción? ¿Se aplica al POI, a la entrada o a ambos? | ver plantilla |
| `h4.invalidation_rules` | ¿Qué invalida el setup? | `close/wick_above_valid_high`, `close/wick_above_poi_high` (lista vacía permitida) |

### Evento habilitante
| Parámetro | Pregunta | Opciones |
|---|---|---|
| `h4.enabling_events.sequence` | ¿Qué evento o secuencia habilita M15? | `idm_sweep`, `poi_touch`, `poi_mitigation` |
| `h4.enabling_events.timeframe` | ¿El evento se detecta en el cierre H4 o en M15? | `H4`, `M15` |
| `sweep_mode` | ¿«Tomar liquidez» exige solo superar el nivel, o superarlo y cerrar por debajo? | `wick_above`, `wick_above_close_below` |
| `mitigation_mode` / `mitigation_fraction` | ¿Qué cuenta como mitigación del POI? | `penetration_fraction` (0–1], `close_inside` |

### M15
| Parámetro | Pregunta | Opciones |
|---|---|---|
| `m15.window_max_bars` | ¿Cuánto tiempo tras el evento se busca la entrada? | entero ≥ 1 |
| `m15.swing_left/right/tie_rule` | Definición del swing M15 | — |
| `m15.confirmation.type` / `label` | Confirmación (por ahora solo ruptura bajista de un swing low; `label` = tu nombre, p. ej. «CHOCH») | `structure_break_down` |
| `m15.confirmation.break_source` | ¿Se confirma por cierre o por mecha? | `close`, `wick` |
| `m15.confirmation.reference_swing` | ¿Qué swing low debe romperse? | `most_recent_unbroken_swing_low`, `swing_low_formed_after_event` |
| `m15.leg_high` | Máximo del tramo M15 (para el SL y las zonas) | `highest_high_from_event_bar`, `last_swing_high_before_break` |
| `m15.entry.*` | ¿Entrada a mercado o límite en una zona M15 (OB/FVG, nivel y caducidad)? | ver plantilla |

### Riesgo, costes y ejecución
| Parámetro | Pregunta |
|---|---|
| `risk.initial_equity`, `sizing_mode`, `risk_percent` / `fixed_quantity`, `point_value`, `quantity_step` | Capital, riesgo por operación y especificación del contrato |
| `risk.stop_loss.type` / `buffer` / `distance` | Referencia y margen del SL (`m15_leg_high`, `h4_valid_high`, `h4_poi_high`, `fixed_distance`) |
| `risk.take_profit.type` / `value` | TP (`rr_multiple`, `h4_range_low`, `fixed_distance`) |
| `costs.*` | Base de precio, spread, slippage y comisión |
| `execution.same_bar_sl_tp_policy` | Qué asumir si SL y TP se tocan en la misma vela |
| `execution.max_open_trades`, `one_signal_per_setup`, `after_window_expiry` | Gestión de varias señales por setup |

### Reglas que el enunciado no menciona y que no están implementadas (requieren definición)
- Cierres parciales, break-even, trailing stop.
- Si el setup H4 se invalida con una operación ya abierta: ¿se cierra o se mantiene? Hoy se mantiene hasta su SL o TP.
- Filtros de sesión u horario, noticias y días de la semana.
- Exigir que el POI no esté mitigado antes del evento, o que el FVG no esté parcialmente relleno.
- Validar el IDM como requisito de validez del BOS (algunas escuelas SMC exigen barrer el IDM para que el BOS cuente).
- Otras confirmaciones M15 (velas envolventes, cambio de carácter con desplazamiento, FVG obligatorio, etc.).
