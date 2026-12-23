# NASDAQ ALGO SYSTEM

Infraestructura de investigación y señales intradía para MNQ/NQ. **Investigación: ninguna estrategia se da por rentable
sin validación fuera de muestra. No ejecuta órdenes reales.**

Estado: fases 1-2 (inspección y capa de datos) terminadas → `research/reports/fase1_2_datos.md`.

```
python main.py validate --symbol NQ     # carga, valida y guarda data/processed/NQ_1m.parquet + informe
python -m pytest -q tests
```
Zona de referencia America/New_York (datos en UTC). Precios sin ajustar por vencimientos (documentado).
