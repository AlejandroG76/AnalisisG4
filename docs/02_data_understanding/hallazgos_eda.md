# Fase 2 — Hallazgos del Análisis Exploratorio (EDA)

Grupo 4 · Data Analyst · Fuente: BTS On-Time Performance 2012–2022 · Notebook: `notebooks/02_da_eda_retrasos.ipynb`
Figuras en `reports/figures/` · Tablas en `reports/tablas/`

## 1. Cobertura y calidad de datos

- **Cobertura completa:** 132 de 132 meses (2012–2022) y **67,438,521 vuelos programados**. De ellos, 65,924,134 operaron (ni cancelados ni desviados).
- **Esquema estable:** las 56 columnas seleccionadas existen en todos los meses. No hubo cambios de nombre ni de estructura en el periodo.
- **Nulos esperados:** 1,357,140 vuelos cancelados (2.0 %) no tienen `ArrDelay`, lo cual es correcto porque no volaron. Las columnas de causa de retraso solo se llenan cuando `ArrDel15 = 1`.
- **Nulos inesperados:** solo **354** vuelos operados sin `ArrDelay` (0.0005 %). Su impacto es despreciable y se excluyen del análisis.
- **Reglas de validez:** 0 distancias inválidas, 0 horas programadas fuera de rango y 0 cancelaciones sin motivo. La suma de las 5 causas cuadra con `ArrDelayMinutes` en todos los vuelos retrasados salvo 3.
- **Outliers (IQR):** Q1 = −14 min, Q3 = 7 min, IQR = 21 min, límites [−45.5, 38.5]. **6.1 millones de vuelos (9.3 %)** quedan fuera de esos límites. Se **marcan y no se eliminan**: la mayoría son retrasos reales por tormentas o fallas. Se identificaron dos valores que requieren verificación: un adelanto de −411 min, probablemente un error de captura, y un retraso máximo de 3,864 min (unas 64 h).

## 2. Distribución de los retrasos

- La distribución tiene **cola larga a la derecha**: la **mediana es −6 min** (el vuelo típico llega 6 minutos antes), mientras que la **media es +4.3 min** y el P99 llega a 175 min. Por eso se reporta la mediana y no la media.
- Por categoría: el 64.7 % llega adelantado o a tiempo, el 16.9 % con retraso leve (<15 min), el 12.6 % moderado (15–59), el 4.9 % severo (60–179) y el 0.9 % extremo (≥180).

## 3. KPIs anuales (línea base del Business Understanding)

| Año | Vuelos | OTP % | % cancelados |
|---|---|---|---|
| 2012 | 6.10 M | 83.1 | 1.3 |
| 2014 | 5.82 M | 78.2 | 2.2 |
| 2019 | 7.42 M | 80.9 | 1.8 |
| 2020 | 4.69 M | **90.2** | **6.0** |
| 2021 | 6.00 M | 82.8 | 1.7 |
| 2022 | 6.73 M | 78.9 | 2.7 |

**Línea base prepandemia (2019): OTP 80.9 % y cancelación 1.8 %.**

## 4. Hallazgos por objetivo

**O1 · Aeropuertos (PN-01, PN-02)**
- El mayor % de salidas retrasadas (aeropuertos con ≥100 mil vuelos) lo tienen **Chicago Midway (26.4 %), Houston Hobby (24.7 %), Dallas Love Field (24.7 %), Newark (24.1 %) y Baltimore (22.8 %)**.
- Midway, Hobby, Love Field y Baltimore son aeropuertos donde **Southwest (WN)** concentra sus operaciones. En todos ellos la causa principal es el **avión tardío** (41–47 % de los minutos). El retraso se arrastra por la red de la aerolínea, no lo genera el aeropuerto.
- **Newark (EWR)** es distinto: tiene el mayor tiempo de taxi de salida del top 10 (22 min frente a 11–17 en los demás). Ahí el problema es **congestión** del aeropuerto. Fort Lauderdale (FLL) es el del top 10 con mayor peso de NAS (28 %).

**O2 · Estacionalidad (PN-03, PN-04, PN-12)**
- **Meses críticos:** junio (22.6 %), julio (22.1 %) y diciembre (21.7 %). Los mejores son septiembre (14.5 %) y noviembre (15.0 %). La prueba chi-cuadrado confirma que la diferencia entre meses es significativa (χ² = 311,781; p < 0.001).
- **Hora del día:** el % de retraso sube de **7.8 % en vuelos de las 5 a.m. a 25.7 % en los de las 7 p.m.** Es el efecto cascada: los retrasos se acumulan durante el día. Esto coincide con que el avión tardío sea la causa principal.
- **Festivos:** la semana de **Navidad es la peor** (26.6 % de retrasos y 3.7 % de cancelaciones frente a 18.3 % y 2.0 % en días normales). En cambio, **Acción de Gracias es mejor que un día normal** (14.7 % y 0.65 %). El 4 de julio queda apenas por encima de lo normal (19.5 %).
- **Programado vs. real:** los vuelos recuperan tiempo en el aire. La recuperación crece con la distancia, de ~3 min en vuelos de menos de 250 millas a ~8 min en los de más de 2,000. Es evidencia de holgura (*padding*) en los horarios programados.

**O3 · Aerolíneas (PN-05, PN-06)**
- **Mejor OTP promedio 2012–2022:** Hawaiian (HA, 89.6 %), Delta (DL, 86.5 %, la mejor de las grandes), Endeavor (9E, 85.7 %) y Alaska (AS, 85.2 %).
- **Peor OTP:** Allegiant (G4, 75.5 %), JetBlue (B6, 76.0 %) y Frontier (F9, 76.0 %).
- **Causa dominante:** en la mayoría de aerolíneas es el **avión tardío**, y en Southwest llega al 50 %. En Spirit (NK, 45 %) y Virgin America (VX, 43 %) domina el **NAS**, propio de quienes operan en aeropuertos congestionados. En Hawaiian domina la propia **aerolínea** (61 %), aunque tiene el mejor OTP.

**O4 · Clima y geografía (PN-07)**
- El clima extremo (`WeatherDelay`) explica solo el **4–6 % de los minutos** de retraso: 5.9 % en invierno y 3.9 % en otoño. El NAS aporta ~22 % en todas las estaciones.
- **Limitación:** el clima no extremo se registra dentro de NAS, así que el impacto real del clima está subestimado. Cuantificarlo requiere datos meteorológicos externos (PN-08), que quedan como mejora futura.

**O5 · COVID-19 (PN-09, PN-10)**
- El volumen cayó al **28 % del nivel de 2019 en mayo de 2020** (51 % en abril).
- La recuperación fue gradual: 62 % en enero de 2021, 89 % en julio de 2021 y ~90–93 % durante todo 2022. **A diciembre de 2022 el volumen todavía no recuperaba el nivel de 2019.**
- En **2020 el OTP fue el mejor del periodo (90.2 %)**: con menos vuelos había menos congestión. Al mismo tiempo, las **cancelaciones se triplicaron (6.0 %)**.
- En **2022 el OTP cayó a 78.9 %**, por debajo de 2019, y la cancelación subió a 2.7 %. Al volver la demanda, el sistema operó con menos capacidad.

## 5. Implicaciones para el modelo (Fase 5)
- `DepDelay`, `TaxiOut` y las causas de retraso tienen relación directa con el retraso de llegada, pero **se excluyen como predictores** porque no se conocen antes de la salida (fuga de datos).
- Las variables candidatas con mayor señal según el EDA son la **hora programada**, el **mes**, la **aerolínea** y el **aeropuerto**.
- El año 2020 es atípico y se excluye del entrenamiento.
