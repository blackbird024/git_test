# Fase 6 · motor de backtest por eventos

- `src/backtesting/engine.py`: velas de 1 min RTH; por minuto: (1) stop/objetivo dentro de la vela — si toca los dos
  se supone el STOP (sin ticks, conservador) y los huecos se llenan a la apertura; (2) decisión de la estrategia al
  cierre con velas ≤ i; (3) llenado al cierre (`close`) o a la apertura siguiente (`next_open`) con deslizamiento en
  contra; (4) cierre obligatorio a las 15:55 ET. Costes: 2 ticks/lado (también en el objetivo, conservador) +
  0,75 $/lado. Gestión de riesgo diaria: máx. operaciones, máx. pérdidas seguidas, pérdida máxima diaria, tamaño fijo
  o por % de riesgo con tope de contratos.
- `src/backtesting/metrics.py`: neto, beneficio y pérdida brutos, PF, acierto, ganancia/pérdida media, esperanza,
  R medio, caída máxima, factor de recuperación, Sharpe y Sortino diarios (los días sin operaciones cuentan como 0),
  racha de pérdidas, operaciones/día, y desgloses mensual, anual, por día de la semana, hora, largo/corto.
- `src/backtesting/adapters.py`: banda de ruido y ORB conectadas al motor.
- 7 pruebas nuevas (37 en total).

## Banda de ruido original en el motor nuevo (NQ 2018-2026, 1 MNQ)
| Llenado | Ops | Neto | PF | Acierto | Caída máx. | Sharpe | Sortino | Ops/día | Racha |
|---|---|---|---|---|---|---|---|---|---|
| Cierre de la vela | 3.111 | +27.719 $ | 1,21 | 39,9 % | −1.776 $ | 1,47 | 2,62 | 1,43 | 13 |
| Apertura siguiente | 3.111 | +27.451 $ | 1,21 | 39,9 % | −1.783 $ | 1,45 | 2,60 | 1,43 | 13 |

El laboratorio daba +29.208 $ comprobando stop/objetivo con velas de 5 min; con velas de 1 min y el objetivo
pagando también deslizamiento sale un 5 % menos. Llenar a la apertura siguiente apenas cambia el resultado (−268 $).
Esto valida el motor; la validación estadística por periodos llega en las fases 7-8.
