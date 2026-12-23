# Fase 4 · módulo de banda de ruido

- `src/strategies/noise_band.py`: σ por 3 métodos (`tod` = original por hora del día, `atr` = ATR diario × √t,
  `rv` = volatilidad realizada diaria × √t), multiplicador configurable, ancla con hueco (máx/mín de apertura y cierre
  de ayer), revisiones configurables (por defecto cada 30 min desde las 10:00 ET), última entrada configurable,
  salida por banda y por referencia (media del día o VWAP) y filtros opcionales: volatilidad mínima, no perseguir
  (extensión máxima), confirmación con VWAP y volumen relativo mínimo. Todos desactivados por defecto.
- 7 pruebas nuevas (25 en total, todas pasan).
- **Réplica del laboratorio** (`research/fase4_replica.py`, método `tod`, m = 1, 50/100, salida por banda/media, 1 MNQ,
  coste 1,75 pts): **+29.207 $ frente a +29.208 $** del laboratorio. El módulo reproduce la lógica validada.
  (Comprobación de código: la validación estadística y la de los demás métodos/filtros es de las fases 6-8.)
