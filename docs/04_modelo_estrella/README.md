# Fase 4 — Modelo dimensional

Grupo 4 · Vuelos domésticos de EE. UU. 2012–2022 · Responsable: BI Analyst · Versión 1.0

![Diagrama del modelo](modelo_estrella.png)

## 1. Tipo de modelo y grano

Es una **constelación**: dos tablas de hechos que comparten dimensiones.

| Tabla de hechos | Grano (1 fila =) | Comparte |
|---|---|---|
| `fact_flights` | Un vuelo programado, incluidos los cancelados y desviados | Todas las dimensiones |
| `fact_clima_diario` | Un aeropuerto en un día (solo los 30 con más tráfico) | `dim_fecha`, `dim_airport` |

Se guardan los cancelados y desviados para que la puntualidad se calcule como BTS: sobre todos los vuelos programados.

## 2. Dimensiones

| Dimensión | Contenido | Fuente | Rol en el modelo |
|---|---|---|---|
| `dim_fecha` | Año, trimestre, mes, semana, día, fin de semana, festivo | `FlightDate` + librería `holidays` | Fecha de salida programada |
| `dim_hora` | Hora 0–23 y franja horaria | Se genera en el script | Hora de salida y hora de llegada programadas |
| `dim_airline` | Código y nombre de la aerolínea | Lookup `L_UNIQUE_CARRIERS` | Aerolínea que reporta |
| `dim_airport` | IATA, nombre, ciudad, estado, región, coordenadas, zona horaria | Lookup `L_AIRPORT_ID` + coordenadas externas | Origen y destino |
| `dim_cancelacion` | Código y motivo | Lookup `L_CANCELLATION` | Motivo; `N` = no aplica |

`dim_airport` y `dim_hora` se usan dos veces desde `fact_flights` (*role-playing dimensions*). La dimensión con información de "Get Lookup Table" que pide el enunciado está en `dim_airline`, `dim_airport` y `dim_cancelacion`.

## 3. Medidas de `fact_flights`

| Grupo | Columnas | Columna BTS |
|---|---|---|
| Indicadores 0/1 | `salida_retrasada`, `llegada_retrasada`, `cancelado`, `desviado` | `DepDel15`, `ArrDel15`, `Cancelled`, `Diverted` |
| Retrasos (min) | `retraso_salida`, `retraso_llegada` | `DepDelay`, `ArrDelay` |
| Calculadas | `retraso_total`, `categoria_retraso` | Ver §4 |
| Duración y taxi (min) | `duracion_programada`, `duracion_real`, `tiempo_aire`, `taxi_salida`, `taxi_llegada` | `CRSElapsedTime`, `ActualElapsedTime`, `AirTime`, `TaxiOut`, `TaxiIn` |
| Distancia | `distancia` (millas) | `Distance` |
| Causas (min) | `min_aerolinea`, `min_clima`, `min_nas`, `min_seguridad`, `min_avion_previo` | `CarrierDelay`, `WeatherDelay`, `NASDelay`, `SecurityDelay`, `LateAircraftDelay` |

Las causas solo vienen informadas cuando la llegada tiene 15 minutos o más de retraso. En los demás vuelos son nulas, y ese nulo significa "no aplica".

## 4. Decisiones aprobadas por el grupo

| Tema | Decisión |
|---|---|
| `retraso_total` | Minutos de retraso de llegada; los adelantos cuentan como 0. Nulo si el vuelo se canceló o desvió |
| `categoria_retraso` | Menos de 15, 15–29, 30–59, 60–119 y 120 min o más |
| Franjas horarias | Madrugada 0–5 h, Mañana 6–11 h, Tarde 12–17 h, Noche 18–23 h |
| Puntualidad (K1) | Vuelos puntuales ÷ vuelos completados, sin contar cancelados ni desviados. Es la definición del KPI K1 y la que usa el EDA. Con la fórmula de BTS, que sí los cuenta, 2012–2022 bajaría de 81.6 % a 79.7 % |
| Festivos | `es_festivo` marca el día exacto. `periodo_festivo` marca una ventana de ±3 días alrededor de Acción de Gracias, Navidad y el 4 de julio, igual que el EDA (PN-04) |
| Aerolíneas | Se incluyen todas; las comparaciones entre años usan solo las que reportan todo el periodo, por el cambio de umbral de BTS en 2018 |
| Clima | Diario, solo en los 30 aeropuertos con más tráfico |
| Dashboard | Looker Studio, alimentado por tablas agregadas (§5) |

`retraso_total` y `categoria_retraso` las calcula PostgreSQL (columnas generadas), por lo que **no se incluyen en la carga**.

## 5. Tablas para el dashboard

Son vistas materializadas que guardan **sumas y conteos**, no porcentajes. En Looker Studio cada KPI se calcula como `SUM(numerador) / SUM(denominador)`, así el resultado es correcto con cualquier filtro.

| Vista | Nivel de detalle | Alimenta |
|---|---|---|
| `agg_dash_aeropuerto_mes` | Mes × aerolínea × aeropuerto | KPIs, ranking, mapa, distribución, duración, causas |
| `agg_dash_patron_horario` | Mes × día de semana × franja × aerolínea × periodo festivo | Mapa de calor y festivos |
| `agg_dash_clima_diario` | Día × aeropuerto (30 aeropuertos) | Gráfico de clima |

En `agg_dash_aeropuerto_mes`, las columnas `lleg_*` cuentan los vuelos que **llegan** al aeropuerto y las `sal_*` los que **salen**. Cada vuelo aparece una vez en cada grupo, así que nunca se suman entre sí.

Ejemplos de KPIs en Looker Studio:

| KPI | Fórmula |
|---|---|
| K1 Puntualidad | `SUM(lleg_puntuales) / SUM(lleg_completadas)` |
| K2 Salidas retrasadas | `SUM(sal_retrasadas) / SUM(sal_operadas)` |
| K3 Cancelación | `SUM(lleg_canceladas) / SUM(lleg_programadas)` |
| K5 Retraso medio | `SUM(lleg_min_retraso) / SUM(lleg_completadas)` |
| K7 Parte del clima | `SUM(min_clima) / SUM(min_aerolinea + min_clima + min_nas + min_seguridad + min_avion_previo)` |

## 6. Archivos y orden de ejecución

| Orden | Archivo | Qué hace |
|---|---|---|
| 1 | `docs/04_modelo_estrella/01_modelo_estrella.sql` | Crea tablas y carga `dim_hora` y `dim_cancelacion` |
| 2 | Pipeline ETL (Data Engineer) | Carga las dimensiones restantes y los hechos |
| 3 | `docs/04_modelo_estrella/02_indices_y_dashboard.sql` | Crea índices y las tres vistas del dashboard |
| 4 | `docs/04_modelo_estrella/03_validacion.sql` | 17 pruebas internas; todas deben decir OK |
| 5 | `docs/04_modelo_estrella/04_referencias_eda.sql` | Compara el dashboard con las cifras del EDA |

Si se recargan datos: `REFRESH MATERIALIZED VIEW <vista>;`

El diagrama se regenera pegando `modelo_estrella_1.dbml` en [dbdiagram.io](https://dbdiagram.io).

## 7. Validación

`03_validacion.sql` comprueba que las vistas suman lo mismo que `fact_flights` (vuelos, puntuales, cancelados, minutos de retraso), que no hay duplicados y que los indicadores son coherentes entre sí. Su resultado con datos reales es la evidencia del criterio de aceptación 3 (los KPIs del dashboard coinciden con la base).

`04_referencias_eda.sql` compara las vistas con las cifras del EDA (2012–2022):

| Indicador | Valor del EDA |
|---|---|
| Vuelos programados | 67,438,521 |
| Vuelos completados | 65,924,134 |
| % cancelados | 2.0 % |
| % desviados | 0.2 % |
| % puntual (K1) | 81.6 % |
| Retraso medio de llegada | 12.6 min |

El % puntual por año está en `reports/tablas/f2_kpis_por_anio.csv` (por ejemplo, 2019 = 80.9 % y 2022 = 78.9 %).

El modelo se probó con 20 000 vuelos simulados: las 17 pruebas dieron OK y los 10 KPIs coincidieron con un cálculo independiente. **Pendiente:** probarlo con un mes real de BTS.

## 8. Pendientes

- [ ] Unificar los rangos de `categoria_retraso`: el modelo usa los aprobados por el grupo (<15, 15–29, 30–59, 60–119, 120+) y el EDA usa otros (adelantado, <15, 15–59, 60–179, 180+)
- [ ] Unificar el ranking de aerolíneas: el EDA promedia el OTP de cada año y el dashboard calcula el OTP del periodo completo (puntuales ÷ completados)
- [ ] Ajustar los rangos de lluvia del dashboard con los datos reales
- [ ] Probar la carga con un mes real y medir el tamaño de las vistas para Looker Studio
