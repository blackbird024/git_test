# NASDAQ ALGO SYSTEM

Investigación y señales intradía para MNQ/NQ. **No ejecuta órdenes reales.** Estrategia validada: banda de ruido
(PF ≈ 1,2 fuera de muestra). ORB y VWAP como entrada: descartados con datos.

```
python main.py validate --symbol NQ      # datos → data/processed/NQ_1m.parquet + validación
python main.py paper --desde 2025-01-01  # papel (reproducción histórica; alertas solo en logs/)
python main.py dashboard                 # panel Streamlit
python -m pytest -q tests                # 51 pruebas
```
Informes por fase en `research/reports/` (fase1_2 … fase10_11_12). Zona de referencia America/New_York.
