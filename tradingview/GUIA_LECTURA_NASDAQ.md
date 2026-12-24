# Guía de lectura direccional del Nasdaq (NQ/MNQ) · sesión de Nueva York

Objetivo: aprender a **leer** la dirección probable durante la sesión, por ti mismo. Separamos siempre
**A. dirección** (¿sube, baja o rango?) de **B. ejecución** (¿dónde y cuándo entrar?). Esta guía es solo A.

Tipos de evidencia usados: **[A]** académica revisada · **[L]** nuestro laboratorio (NQ 2018-2026, sin información
futura, con costes) · **[P]** experiencia de profesionales (libros, práctica), sin estudio estadístico · **[O]** opinión.

---

## 1. Conclusión
1. **La mejor lectura direccional intradía es la de «aceptación fuera del ruido»**: el mercado te dice la dirección
   cuando el precio se aleja de la apertura (y del cierre de ayer) **más de lo que es normal a esa hora** y **se queda
   allí** (cierra fuera en las revisiones de media hora). Dentro de ese margen, no hay dirección: es ruido.
   - [A] Zarattini, Aziz y Barbon (2024) lo documentan en el SPY 2007-2024 ([SSRN 4824172](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=4824172), [SFI](https://www.sfi.ch/de/publications/n-24-97-beat-the-market-an-effective-intraday-momentum-strategy-for-s-p500-etf-spy)).
   - [L] En NQ: cuando el precio está fuera de la banda a las 10:30 NY, el resto del día sigue en esa dirección el
     **58,6 %** de las veces (+13 pts de media); solo pasa en **~28 % de los días**. El resto: **sin dirección**.
   - [A] Encaja con el momentum intradía de mercado (Gao, Han, Li y Zhou, 2018, [JFE](https://ideas.repec.org/a/eee/jfinec/v129y2018i2p394-414.html)): los movimientos
     tempranos tienden a continuar, sobre todo al final de la sesión.
2. **La mayoría de los días no hay ventaja direccional.** Reconocer un día NEUTRAL es la habilidad más rentable.
3. **Predecir antes de la apertura no funciona** [L]: dirección de ayer 50,1 %, hueco 51,5 %, perfil de ayer = azar.
4. Lo que suele creerse y no hemos podido confirmar con datos [L]: BOS/CHoCH, order blocks, FVG, ORB, VWAP como
   entrada, perfil de volumen como sesgo, cruces de medias. No significa que «no sirvan nunca», significa que **no
   añaden dirección medible** por encima de la anterior. Úsalos, si acaso, como mapa de niveles.

## 2. Las metodologías, una a una
| Metodología | Qué intenta identificar | Cómo ayuda a la dirección | Limitaciones | Evidencia |
|---|---|---|---|---|
| **Auction Market Theory** | Si el mercado busca precio (desequilibrio) o negocia en un rango (equilibrio) | Aceptación de precios nuevos = tendencia; rechazo = vuelta al valor | Conceptual; «aceptación» se define a ojo | [P] Steidlmayer, Dalton (*Mind over Markets*). La idea de aceptación fuera del ruido es su versión medible [L] |
| **Market Profile / Initial Balance** | Valor del día (TPO), IB = primera hora, días de tendencia vs rango | Extensión del IB con aceptación → día de tendencia | Clasificación del tipo de día a posteriori; IB ocurre tarde (10:30) | [P]; [L] perfil de ayer como sesgo = azar |
| **Volume Profile (POC, VAH, VAL)** | Precios con más volumen (valor) | Fuera del área de valor y aceptado → tendencia | Niveles útiles como referencia, no como dirección | [L] niveles VAH/VAL/POC y sesgo del perfil: sin ventaja |
| **VWAP / VWAP anclado** | Precio medio ponderado; referencia de ejecución institucional | Encima/debajo = quién va ganando desde la apertura | Nació como referencia de ejecución (Berkowitz, Logue y Noser, 1988), no como predictor | [L] lado del VWAP acierta 52 %; como entrada PF 0,90-0,99; como filtro no mejora |
| **Market Structure** (HH/HL, BOS, CHoCH) | Tendencia por máximos y mínimos | Estructura alcista → sesgo alcista | Pivotes se confirman tarde; en el gráfico «acierta» a posteriori | [L] estructura LuxAlgo, setups SMC: sin ventaja fuera de muestra |
| **Liquidez** (PDH/PDL, ONH/ONL, iguales, barridos) | Dónde hay stops; si el precio los «caza» | Barrido + rechazo = posible giro | Se ve claro solo a posteriori | [L] tras el 1.er barrido del rango 15:30-16:00 Italia el precio **sigue** 55-66 %: el barrido no implica giro |
| **Order flow / footprint / CVD** | Agresión de compradores/vendedores, absorción | Delta a favor del movimiento = participación genuina | Necesita datos de operaciones o libro; ruido enorme; caro | [A] el desequilibrio de órdenes explica cambios de precio a **segundos/minutos** (Cont, Kukanov y Stoikov, [arXiv](https://arxiv.org/abs/1011.6402)); no hay evidencia sólida de que prediga la dirección del **día**. **No lo hemos podido medir** (sin datos) |
| **Opening Range / Opening Drive** | Ruptura del rango inicial | Ruptura aceptada → dirección | Muchas rupturas falsas; depende del mercado | [A] ORB rentable en petróleo (Holmberg y otros, 2013, [FRL](https://ideas.repec.org/a/eee/finlet/v10y2013i1p27-33.html)); [L] en NQ 12 variantes sin ventaja |
| **Wyckoff** | Acumulación/distribución, spring/upthrust | Fase del mercado | Muy interpretativo; fases se reconocen después | [P]; sin estudios estadísticos sólidos que yo conozca |
| **ICT / SMC** | Liquidez, FVG, OTE, PO3 | Barrido + desplazamiento + FVG | Reglas ambiguas; mucha selección a posteriori | Sin evidencia académica; [L] PO3, FVG, setups SMC: sin ventaja |
| **Intermercado** (ES, VIX) | Si el resto del mercado confirma | NQ y ES en la misma dirección = movimiento amplio | VIX va a la vez que el precio (no lo anticipa en intradía); ES y NQ se mueven juntos | [L] diferencial NQ/ES sin ventaja; ES como confirmación: no medido aún |

**Conclusión de la tabla:** casi todas las escuelas describen la misma idea —**aceptación de precios nuevos con
participación** = tendencia; **rechazo** = rango o giro— con distintas herramientas. La forma más objetiva y con
mejor evidencia de medir esa aceptación es la **banda de ruido**. Las demás aportan **mapa** (niveles), no dirección.

## 3. ¿Quién tiene el control? (cómo leerlo con lo que puedes ver)
- **Aceptación**: cierres de 5 min (y sobre todo los de cada media hora) **fuera** de la banda o del nivel. Una
  mecha fuera y cierre dentro = **rechazo**.
- **Iniciativa vs respuesta** (AMT): iniciativa = compran por encima del valor (rompen y se quedan); respuesta =
  compran barato dentro del rango. Iniciativa sostenida = dirección; respuesta = rango.
- **Desplazamiento**: velas grandes, de cuerpo lleno, en una dirección, con volumen por encima de lo normal a esa hora.
- **Ruptura falsa**: rompe un nivel (PDH, IB, banda) y **en la siguiente revisión vuelve dentro**. Es la señal más
  clara de NEUTRAL o de giro.
- **VWAP**: recuperarlo (reclaim) o perderlo (rejection) cuenta como contexto, no como dirección por sí solo.
- **Absorción y delta**: solo con footprint; muy subjetivo. Para dirección del día, prioridad baja.

## 4. Las 4 herramientas que importan
1. **Banda de ruido** (tu indicador «Ruido NY»): la única medida de dirección con evidencia.
2. **Niveles**: cierre y máximo/mínimo de ayer, máximo/mínimo nocturno, apertura del día, IB (09:30-10:30 NY).
3. **VWAP de la sesión** (con σ ±1): contexto de quién va ganando.
4. **ES en paralelo** (gráfico de 5 min): confirma si el movimiento es de todo el mercado.
Ignora: osciladores (RSI, MACD), cruces de medias, order blocks y FVG como señal, noticias de redes, opiniones.

## 5. Protocolo diario (horas de España)
**Antes de las 15:30**
1. Gráficos: NQ (o MNQ) 5 min con «Ruido NY» + VWAP; ES 5 min con VWAP; NQ 1 h para el contexto.
2. Marca: cierre de ayer, máximo/mínimo de ayer, máximo/mínimo nocturno. Anota el calendario (datos 14:30/16:00).
3. Hueco: ¿abre por encima o por debajo del cierre de ayer y cuánto? (dato, no sesgo).
4. **Sesgo antes de la apertura: NEUTRAL** (la evidencia dice que aquí no hay ventaja).

**15:30-15:45 (primeros 15 min)**
5. Observa el impulso de apertura y dónde queda el precio frente a la apertura, el VWAP y el cierre de ayer.
   No decidas todavía: los primeros minutos tienen el mayor ruido.

**16:00 y cada media hora hasta las 19:00**
6. ¿Cierre de 5 min **fuera** de la banda? Sí → sesgo en esa dirección. No → NEUTRAL.
7. ¿El precio está del mismo lado del VWAP? ¿ES también fuera de su rango/del mismo lado de su VWAP?
8. ¿Hay ruptura falsa reciente (fuera y vuelta dentro)? → NEUTRAL.
9. Anota la lectura y la hora en la plantilla.

**Durante la sesión**: el sesgo se **mantiene** mientras el precio siga fuera; se **invalida** cuando en una
revisión vuelve dentro o cruza la media/VWAP del día. No se «defiende» una idea: se actualiza.

## 6. Árbol de decisiones (en cada revisión de media hora)
1. ¿Hay noticia de alto impacto en los próximos 15 min o acaba de salir con vela enorme? → **NO OPERAR / esperar**.
2. ¿El cierre está **fuera** de la banda de ruido?
   - No → **NEUTRAL** (rango; no hay dirección).
   - Sí, por encima → hipótesis **BULLISH**; por debajo → **BEARISH**. Sigue.
3. ¿Es la primera revisión fuera o ya llevaba fuera la anterior? (Las dos valen; más revisiones fuera = más aceptación.)
4. ¿Está del mismo lado del VWAP? Sí → mantiene. No → baja la confianza (sigue valiendo, pero sin confirmación).
5. ¿ES va en la misma dirección? Sí → mantiene. No (divergencia) → confianza baja.
6. ¿En la revisión anterior hubo una ruptura falsa en sentido contrario? → **NEUTRAL** hasta la siguiente revisión.
7. Resultado: **BULLISH / BEARISH** (con confianza alta si 4 y 5 confirman) o **NEUTRAL**.
**No operar** si: NEUTRAL, noticia, después de las 19:00 (entradas), o has alcanzado tu límite diario.

## 7. Ejemplos reales (NQ, 2026; precios del futuro continuo)
- **20-nov-2026 · día de tendencia bajista.** Abrió 26.322, por debajo del cierre de ayer (26.588). A las 10:30 NY
  (16:30 España) cerró 26.050, **bajo la banda** (26.058) y bajo el VWAP (26.229): BEARISH. El resto del día cayó
  **−916 puntos** (cierre 25.134). Lectura correcta: aceptación fuera del ruido.
- **5-jun-2026 · tendencia bajista.** A las 10:30 NY: 29.825, bajo la banda (29.948) y el VWAP (29.900). Resto del
  día: **−809 puntos**.
- **7-ene-2026 · día de rango.** A las 10:30 NY: 25.867, **dentro** de la banda (25.694-25.911). NEUTRAL. Rango del
  día ~225 pts; el resto del día se movió −32 pts. Lectura correcta: no había dirección.
- **29-ene-2026 · cuidado, lectura que falla.** A las 10:30 NY: 25.736, bajo la banda (26.013) y el VWAP: BEARISH.
  Hizo mínimo en 25.536 y el resto del día **subió +256 pts** (cierre 25.992). El sistema acierta ~58 %, no siempre:
  la invalidación (vuelta dentro de la banda) es lo que te protege.
Para entrenar, abre estas fechas en Replay de TradingView a las 15:30 de España y lee sin mirar el final.

## 8. Programa de 30 días
- **Días 1-5 · niveles y banda.** Cada día (o en Replay): marca niveles, anota la banda a cada hora. Solo observar.
- **Días 6-12 · Replay a ciegas.** 3 sesiones al día en Replay: lectura en cada revisión (BULLISH/BEARISH/NEUTRAL),
  justificación en una frase, y después mira qué pasó. Mínimo 20 sesiones.
- **Días 13-18 · días neutrales.** Busca a propósito días de rango. Objetivo: que tu tasa de NEUTRAL se parezca a la
  real (~70 % de las revisiones antes de las 11:00 NY son NEUTRAL).
- **Días 19-24 · rupturas falsas e invalidación.** Practica cambiar de lectura cuando el precio vuelve dentro.
- **Días 25-30 · en vivo (papel).** Lectura en vivo 15:30-19:00, plantilla completa, sin operar o en papel.
Al final: compara tus métricas con la referencia del sistema (58 % en días con sesgo). Si tu lectura manual no
supera al indicador, úsalo como ancla y trabaja la ejecución.

## 9. Plantilla diaria y métricas
Archivo: `PLANTILLA_LECTURA_DIARIA.csv` (una fila por revisión). Métricas:
- **Precisión direccional**: % de lecturas BULLISH/BEARISH en las que el resto del día fue en esa dirección.
- **Calidad**: % de lecturas con justificación completa (banda, VWAP, ES, niveles) antes de ver el resultado.
- **Días neutrales**: % de lecturas NEUTRAL en días que terminaron sin tendencia (rango < media de la banda).
- **Anticipación**: hora de tu primera lectura correcta vs hora del máximo/mínimo del día.
- **Consistencia**: precisión por tipo de día (tendencia/rango) y por volatilidad (baja/normal/alta).
