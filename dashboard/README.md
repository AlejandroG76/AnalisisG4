# Fase 5 — Dashboard de puntualidad aérea

Grupo 4 · Vuelos domésticos de EE. UU. 2012–2022 · Responsable: BI Analyst

**Tablero público:** [Puntualidad aérea en EE. UU., 2012–2022](https://datastudio.google.com/reporting/42852183-0750-4330-a7e9-df895f1b9998)

Herramienta: Looker Studio (Data Studio). Diseño previo: [`mockup/`](mockup/).

## Páginas

| Página | Qué responde | Gráficos |
|---|---|---|
| 1. Resumen | ¿Qué tan puntual es el sistema y cómo ha cambiado? | 5 KPI, puntualidad por año, ranking de aerolíneas, distribución de retrasos, volumen por año |
| 2. Aeropuertos | ¿Dónde se concentran los retrasos? | Mapa de llegadas retrasadas, los 10 aeropuertos con más retrasos |
| 3. Patrones y causas | ¿Cuándo y por qué ocurren los retrasos? | Retrasos por mes, mapa de calor día × franja, duración programada vs. real, causas, festivos, clima |

![Resumen](capturas/01_resumen.png)
![Aeropuertos](capturas/02_aeropuertos.png)
![Patrones y causas](capturas/03_patrones.png)

## Filtros

Los tres controles están a nivel de informe y aparecen en todas las páginas.

| Control | Afecta a | No afecta a |
|---|---|---|
| Período (mes) | Todos los gráficos | — |
| Aerolínea | Todos menos clima | Clima (la tabla no tiene aerolínea) |
| Aeropuerto | Resumen y Aeropuertos | Mapa de calor, meses, festivos y clima (sus tablas no tienen aeropuerto) |

En los KPIs de llegadas, el filtro de aeropuerto toma los vuelos que **llegan** a ese aeropuerto; en los de salidas, los que **salen** de él.

## Fuentes de datos

Las tres son vistas materializadas de PostgreSQL exportadas a CSV (ver [`docs/04_modelo_estrella/`](../docs/04_modelo_estrella/)).

| Fuente en Looker | Archivo | Nivel de detalle | Filas |
|---|---|---|---|
| Puntualidad · aeropuerto mes | `agg_dash_aeropuerto_mes.csv` | Mes × aerolínea × aeropuerto | 183,036 |
| Patrones | `agg_dash_patron_horario.csv` | Mes × día × franja × aerolínea × periodo festivo | 68,511 |
| Puntualidad · clima diario | `agg_dash_clima_diario.csv` | Día × aeropuerto (30 con más tráfico) | 120,476 |

## Cómo se calculan los KPIs

Todos se calculan como **suma ÷ suma** sobre las filas filtradas, nunca como promedio de porcentajes.

| KPI | Fórmula en Looker |
|---|---|
| K1 % puntual | `SUM(lleg_puntuales) / SUM(lleg_completadas)` |
| K2 % salidas retrasadas | `SUM(sal_retrasadas) / SUM(sal_operadas)` |
| K3 % cancelados | `SUM(lleg_canceladas) / SUM(lleg_programadas)` |
| K4 % desviados | `SUM(lleg_desviadas) / SUM(lleg_programadas)` |
| K5 Retraso medio de llegada | `SUM(lleg_min_retraso) / SUM(lleg_completadas)` |
| K6 Retraso medio de los retrasados | `SUM(lleg_min_retraso_15) / SUM(lleg_retrasadas)` |
| K7 % de cada causa | `SUM(min_<causa>) / SUM(minutos de las 5 causas)` |
| K8 Duración programada y real | `SUM(dur_min_programada) / SUM(dur_vuelos)` y `SUM(dur_min_real) / SUM(dur_vuelos)` |
| K9 Volumen | `SUM(lleg_programadas)` |
| K10 Taxi de salida y llegada | `SUM(taxi_sal_min) / SUM(taxi_sal_vuelos)` y `SUM(taxi_lleg_min) / SUM(taxi_lleg_vuelos)` |

K1 excluye cancelados y desviados, igual que el EDA. Con la fórmula de BTS, que los cuenta como no puntuales, 2012–2022 daría 79.7 %.

## Verificación contra el EDA

Sin filtros, el tablero coincide con los resultados del Data Analyst ([`reports/tablas/f2_kpis_por_anio.csv`](../reports/tablas/f2_kpis_por_anio.csv)).

| Indicador | Dashboard | EDA |
|---|---|---|
| Vuelos programados | 67,438,448 | 67,438,521 |
| % puntual (K1) | 81.6 % | 81.6 % |
| % cancelados | 2.0 % | 2.0 % |
| % desviados | 0.2 % | 0.2 % |
| Retraso medio de llegada | 12.6 min | 12.6 min |
| % puntual 2019 | 80.9 % | 80.9 % |
| % puntual 2022 | 78.9 % | 78.9 % |
| Festivos: Navidad / 4 de julio / Acción de Gracias | 26.6 % / 19.5 % / 14.7 % retrasadas | 26.6 % / 19.5 % / 14.7 % |

![Verificación](capturas/04_verificacion_eda.png)

## Limitaciones conocidas

- **73 vuelos menos que el EDA** (60 de 2020), descartados en el ETL. Pendiente: documentar la regla.
- **Top 10 de aeropuertos:** solo incluye los 95 aeropuertos con 100,000 llegadas o más en 2012–2022 (campo `aeropuerto_grande`), para que no aparezcan aeropuertos con muy pocos vuelos. La lista es fija y no cambia con los filtros.
- **Mapa:** excluye los territorios (Guam, Saipán, Samoa Americana, Puerto Rico, Islas Vírgenes) para centrar la vista en EE. UU. Cinco aeropuertos no tienen coordenadas (BIH, EAR, IFP, TKI, XWA; 7,340 vuelos).
- **Clima:** solo los 30 aeropuertos con más tráfico. Faltan 64 días de clima en algún aeropuerto (38,606 vuelos, 0.09 %). El 23 % de los días no reporta nieve y se trata como "sin nieve".
- **Ranking de aerolíneas:** algunas solo reportaron parte del periodo (por ejemplo, Virgin America o Horizon Air), por lo que no son comparables año a año.
- **Volumen por año:** la línea "Nivel 2019" es un valor fijo y solo es válida sin filtro de aerolínea o aeropuerto.

## Pendientes

- [ ] Unificar con el EDA los rangos de `categoria_retraso` y el cálculo del ranking de aerolíneas
- [ ] Validación con usuarios (compañeros de otros grupos)
- [ ] Manual de usuario
