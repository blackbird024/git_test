# Zona de ruido NY en MT5 (prueba en papel automática)

`ZonaRuidoNY.mq5` es un Expert Advisor con las reglas del laboratorio: zona de ruido NY, stop 50 pts, objetivo 100 (1:2),
riesgo 200 $ por operación (= 2 MNQ) y mitad de riesgo si el saldo cae 1.000 $ desde su máximo. Por defecto **solo opera en
cuentas demo** (`InpSoloDemo = true`).

## Instalación
1. MT5 → Archivo → Abrir carpeta de datos → `MQL5/Experts/` → copia `ZonaRuidoNY.mq5`.
2. Abre MetaEditor (F4), abre el archivo y pulsa **Compilar** (F7). Si sale algún error, envía una captura.
3. Abre un gráfico del Nasdaq 100 de tu bróker (NAS100 / US100 / USTEC). Cualquier temporalidad: el EA usa velas de 5 min.
4. Arrastra el EA al gráfico, activa «Permitir trading algorítmico» y el botón **Algo Trading** de la barra.
5. Cuenta **demo** de 50.000 $.

## Ajustes que hay que comprobar
- `InpOffsetNY` = diferencia entre la hora del servidor (la del «Observador de mercado») y la de Nueva York.
  Casi todos los brókers MT5 usan 7 (servidor GMT+2/+3). Comprueba: a las 15:30 de Italia el servidor debería marcar 16:30.
  Si marca otra cosa, ajusta el número.
- `InpRiesgoUSD` = 200 (2 MNQ × 50 pts × 2 $). El EA calcula los lotes con el valor del punto de tu símbolo.
- El historial de 5 min debe tener al menos ~15 días (Herramientas → Opciones → Gráficos → Máx. barras).

## Comprobaciones
- Probador de estrategias (Ctrl+R): EA ZonaRuidoNY, símbolo NAS100, M5, «Cada tick basado en ticks reales», últimos meses.
  Las operaciones deberían caer en días/lados/horas parecidos a la lista del laboratorio
  (`laboratorio/reports/ruido_stop50_operaciones_oct_dic_2026.csv`, sin objetivo; con objetivo hay salidas antes).
- Un CFD del índice no es el futuro: el precio y las horas cambian un poco, así que alguna señal puede diferir.
