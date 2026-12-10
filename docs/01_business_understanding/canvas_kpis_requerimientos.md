# Fase 1 — Canvas Data Product, KPIs, Requerimientos y Preguntas de Negocio

Grupo 4 · 2012–2022 · Versión 0.1 (borrador)

## 1. Canvas Data Product

| Bloque | Contenido |
|---|---|
| **Problema** | Los retrasos y las cancelaciones generan costos y no hay una vista integrada de dónde, cuándo y por qué ocurren |
| **Usuarios** | Operaciones de aerolíneas, autoridades aeroportuarias, planificadores, viajeros |
| **Decisiones que apoya** | Reforzar recursos en aeropuertos y franjas críticas, ajustar márgenes de programación, elegir aerolíneas y rutas |
| **Producto de datos** | (1) Dashboard interactivo de puntualidad. (2) Modelo de riesgo de retraso por vuelo. (3) Data mart en estrella reutilizable |
| **Fuentes** | BTS On-Time Performance 2012–2022, BTS Lookup Tables, coordenadas FAA, clima NOAA/Meteostat, festivos de EE. UU. |
| **Procesamiento** | ETL en Python → PostgreSQL (Docker) → modelo estrella → tablas agregadas → dashboard |
| **KPIs** | OTP, tasa de cancelación, tasa de desvío, retraso medio, minutos de retraso por causa (ver §2) |
| **Propuesta de valor** | Una sola fuente de verdad con 11 años de historia que permite comparar aerolíneas y aeropuertos y anticipar riesgos |
| **Métricas de éxito** | Criterios de aceptación (Business Understanding §3.4) |
| **Riesgos** | Volumen, cambios de esquema, cruce con clima, anomalía COVID, fuga de información |
| **Restricciones** | Herramientas gratuitas, hardware personal, plazo del curso |

## 2. KPIs iniciales

Definiciones con los campos del BTS. "Operados" = vuelos no cancelados.

| ID | KPI | Fórmula | Campos BTS | Objetivo |
|---|---|---|---|---|
| K1 | **On-Time Performance (OTP)** | vuelos con `ArrDel15 = 0` ÷ vuelos programados (definición del DOT: cancelados y desviados cuentan como no puntuales) | `ArrDel15`, `Cancelled`, `Diverted` | O1, O3 |
| K2 | **% de salidas retrasadas** | vuelos con `DepDel15 = 1` ÷ vuelos operados | `DepDel15` | O1, O2 |
| K3 | **Tasa de cancelación** | `SUM(Cancelled)` ÷ vuelos programados | `Cancelled`, `CancellationCode` | O3, O5 |
| K4 | **Tasa de desvío** | `SUM(Diverted)` ÷ vuelos programados | `Diverted` | O3 |
| K5 | **Retraso medio de llegada** | `AVG(ArrDelayMinutes)` en vuelos operados | `ArrDelayMinutes` | O1, O3 |
| K6 | **Retraso medio de los vuelos retrasados** | `AVG(ArrDelay)` donde `ArrDel15 = 1` | `ArrDelay` | O1 |
| K7 | **Distribución de causas** | minutos de cada causa ÷ minutos totales de retraso | `CarrierDelay`, `WeatherDelay`, `NASDelay`, `SecurityDelay`, `LateAircraftDelay` | O4 |
| K8 | **Desviación programado vs. real** | `AVG(ActualElapsedTime − CRSElapsedTime)` | `CRSElapsedTime`, `ActualElapsedTime` | Dashboard #4 |
| K9 | **Volumen de vuelos** | `COUNT(*)` por periodo; variación vs. 2019 | — | O5 |
| K10 | **Tiempo de taxi** | `AVG(TaxiOut)`, `AVG(TaxiIn)` por aeropuerto | `TaxiOut`, `TaxiIn` | O1 (congestión) |

## 3. Requerimientos analíticos

| ID | Requerimiento | Prioridad | Fase | Rol |
|---|---|---|---|---|
| RA-01 | Descargar los 132 meses (2012–2022) con las columnas seleccionadas | Alta | F2 | DE |
| RA-02 | Diccionario de datos con tipo, descripción, dominio, % de nulos y justificación de cada columna | Alta | F2 | Adm |
| RA-03 | Informe de calidad: nulos, duplicados, inválidos, outliers, cambios de esquema | Alta | F2 | Adm |
| RA-04 | Unir los códigos de aerolínea y aeropuerto con las BTS Lookup Tables | Alta | F3 | DE |
| RA-05 | Convertir las horas locales `hhmm` a timestamps y estandarizarlas a UTC por la zona horaria del aeropuerto | Alta | F3 | DE |
| RA-06 | Crear columnas derivadas: `retraso_total`, `categoria_retraso`, `semana`, `trimestre`, `es_festivo`, `franja_horaria` | Alta | F3 | DE |
| RA-07 | Integrar el clima diario en los aeropuertos principales | Media | F3 | DE |
| RA-08 | Coordenadas lat/long de los aeropuertos para el mapa | Alta | F3 | DE |
| RA-09 | Modelo estrella en PostgreSQL: `fact_flights` y las dimensiones `dim_airline`, `dim_airport`, `dim_fecha`, `dim_hora`, `dim_estado`, `dim_cancelacion` (lookup) | Alta | F4 | BI + DE |
| RA-10 | Tablas agregadas para el dashboard | Alta | F4/F6 | DE |
| RA-11 | Tres modelos de clasificación con validación temporal y matriz de confusión | Alta | F5 | DAn |
| RA-12 | Dashboard público con los 6 elementos obligatorios | Alta | F6 | BI |
| RA-13 | Versionado de datos y scripts, changelog y linaje | Alta | Todas | Adm |

_Adm = Data Administrator · DAn = Data Analyst · DE = Data Engineer · BI = BI Analyst_

## 4. Preguntas de negocio

| # | Pregunta | Objetivo | KPI |
|---|---|---|---|
| PN-01 | ¿Qué 10 aeropuertos tienen el mayor % de llegadas y salidas retrasadas? ¿Ha cambiado esto entre 2012 y 2022? | O1 | K1, K2 |
| PN-02 | ¿En qué aeropuertos pesan más las causas atribuibles al sistema aéreo (NAS) frente a las de la aerolínea? | O1, O4 | K7 |
| PN-03 | ¿Qué meses, días de la semana y franjas horarias concentran más retrasos? | O2 | K1, K5 |
| PN-04 | ¿Los periodos festivos (Acción de Gracias, Navidad, 4 de julio) aumentan los retrasos y las cancelaciones? | O2 | K1, K3 |
| PN-05 | ¿Qué aerolíneas tienen el mejor y el peor OTP? ¿Es estable su posición en el ranking a lo largo de los años? | O3 | K1 |
| PN-06 | ¿Qué causa de retraso domina en cada aerolínea? | O3, O4 | K7 |
| PN-07 | ¿Cuánto del retraso total se atribuye al clima y en qué regiones o estaciones? | O4 | K7 |
| PN-08 | ¿Existe correlación entre la precipitación o la nieve diaria y el % de retraso o cancelación en un aeropuerto? | O4 | K1, K3 |
| PN-09 | ¿Cuánto cayó el volumen de vuelos en 2020 y cuándo se recuperó el nivel de 2019, por aerolínea? | O5 | K9 |
| PN-10 | ¿El OTP de 2021–2022 es mejor o peor que antes de la pandemia? | O5 | K1, K3 |
| PN-11 | ¿Qué tan bien podemos predecir, antes de la salida, si un vuelo llegará con retraso? ¿Qué variables pesan más? | O6 | F1, recall |
| PN-12 | ¿Los vuelos más largos recuperan tiempo en el aire? (programado vs. real) | O2 | K8 |
