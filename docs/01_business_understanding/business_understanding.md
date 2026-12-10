# Fase 1 — Business Understanding

**Grupo 4 · Periodo de análisis: enero 2012 – diciembre 2022** · Versión 0.1 (borrador) · Responsable: Data Administrator

> **Nota:** BTS no responde desde el 10-dic-2026. Las cifras actuales cubren solo 2012 y se ajustarán al añadir los demás años.
>
> Borrador para revisión del equipo. Lo marcado con 🔲 es una decisión pendiente; las metas numéricas son propuestas a validar con el EDA de la Fase 2.

---

## 1. Determinar los objetivos del negocio

### 1.1 Contexto y problema

Los retrasos y las cancelaciones de vuelos generan costos operativos para las aerolíneas (tripulaciones, combustible, reacomodo de pasajeros) y pérdidas de tiempo para los viajeros. El Departamento de Transporte de EE. UU. considera **puntual** un vuelo que llega menos de 15 minutos después de su hora programada. La información está disponible públicamente (BTS), pero dispersa en archivos mensuales con más de 100 columnas, lo que dificulta responder preguntas sencillas como dónde, cuándo y por qué se producen los retrasos.

**Proceso actual (supuesto):** los responsables de operaciones consultan reportes mensuales agregados del BTS, sin poder cruzar aerolínea, aeropuerto, ruta, temporada y causa en un solo lugar, y sin capacidad de anticipar qué vuelos tienen alto riesgo de retraso.

**Decisión que se quiere apoyar:** dónde y cuándo reforzar recursos (márgenes en la programación, personal de rampa, aeronaves de reserva) y qué aerolíneas, aeropuertos y franjas horarias priorizar para mejorar la puntualidad.

### 1.2 Responsables y usuarios del resultado

| Stakeholder | Interés | Uso del producto |
|---|---|---|
| Gerencia de operaciones de aerolíneas | Mejorar su puntualidad frente a la competencia | Ranking, causas de retraso, riesgo por franja horaria |
| Autoridades aeroportuarias | Congestión y capacidad | Mapa de aeropuertos, retrasos por hora y temporada |
| Planificadores de itinerarios | Diseñar horarios realistas | Comparación programado vs. real, estacionalidad |
| Viajeros y agencias de viaje | Elegir vuelos con menor riesgo | Puntualidad por aerolínea y ruta |

_En el curso, los compañeros de otros grupos actuarán como stakeholders en las pruebas de validación (BI Analyst)._

### 1.3 Objetivos de negocio (el enunciado exige al menos 4)

| # | Objetivo | Indicador de negocio | Valor actual | Meta |
|---|---|---|---|---|
| **O1** | Identificar los aeropuertos con mayor incidencia de retrasos | % de llegadas retrasadas por aeropuerto (≥ 15 min) | 16.9 % en todo el país (2012) | Identificar el top 10 y explicar al menos el 70 % de su retraso por causa |
| **O2** | Determinar patrones estacionales en los vuelos | Variación del % de retraso por mes, día de la semana, hora y festivo | 76.0 % (jul) a 86.3 % (abr) de puntualidad en 2012 | Detectar los picos con diferencias estadísticamente significativas |
| **O3** | Calcular qué aerolíneas presentan mejor desempeño puntual | On-Time Performance (OTP) por aerolínea y año | 81.85 % (2012) | Ranking anual 2012–2022 y su tendencia |
| **O4** | Analizar el impacto del clima y la geografía en los retrasos | Minutos de retraso por causa (`WeatherDelay`, `NASDelay`) y su relación con variables climáticas | Clima extremo: 4.0 % de los minutos (2012) | Cuantificar la relación clima–retraso por región |
| **O5** | Medir el impacto de la COVID-19 y la recuperación del sector (2020–2022) | Variación del volumen de vuelos, la tasa de cancelación y el OTP respecto a 2019 | — | Caracterizar la caída y la recuperación por aerolínea y aeropuerto |
| **O6** | Anticipar qué vuelos llegarán con retraso | Recall y F1 de la clase "retrasado" | Línea base del modelo trivial | Superar al modelo de referencia (ver §3.4) |

> **O5 es propio de nuestro periodo:** el rango 2012–2022 contiene un periodo pre-pandemia estable, el colapso de 2020 y la recuperación. Es un buen diferenciador para la presentación.

---

## 2. Evaluar la situación

### 2.1 Inventario de fuentes y recursos

| Recurso | Detalle | Acceso |
|---|---|---|
| BTS On-Time Performance | 132 archivos mensuales (2012-01 a 2022-12), uno por descarga | Público, sin registro |
| BTS Lookup Tables | `L_AIRPORT_ID`, `L_UNIQUE_CARRIERS`, `L_CANCELLATION`, etc. (exigidas para una dimensión) | Público |
| Coordenadas de aeropuertos | FAA, OurAirports o BTS Master Coordinate (para el mapa) | Público |
| Datos climatológicos | NOAA GHCN-Daily o Meteostat (diario, por estación cercana a cada aeropuerto) | Público / API gratuita |
| Festivos de EE. UU. | Librería Python `holidays` | Libre |
| Infraestructura | Laptops del equipo, Docker + PostgreSQL, Python (pandas/polars, scikit-learn), GitHub, Looker Studio | Propio / gratuito |

### 2.2 Restricciones

- **Volumen:** son unos 6–7 millones de vuelos por año, unos 65–75 millones de filas en total y más de 20 GB en CSV. Una laptop no puede cargar todo en pandas, y Looker Studio no se conecta bien a una base PostgreSQL local con ese volumen.
- **Tiempo:** el plazo es el del curso (🔲 fecha de entrega).
- **Costo:** solo herramientas gratuitas.
- **Privacidad:** no aplica. Los datos son públicos y agregados a nivel de vuelo, sin información personal.
- **Disponibilidad:** el clima no está en BTS y hay que integrarlo de una fuente externa. Las causas de retraso solo vienen informadas para vuelos con 15 minutos o más de retraso.

### 2.3 Supuestos, riesgos y dependencias

| Tipo | Descripción | Mitigación |
|---|---|---|
| Supuesto | Los campos del BTS mantienen su definición durante 2012–2022 | Verificar cambios de esquema en F2 |
| Riesgo | Volumen inmanejable | Ver la decisión de alcance en §2.4 |
| Riesgo | El año 2020 distorsiona las tendencias y los modelos | Analizarlo por separado (O5) y excluirlo del entrenamiento |
| Riesgo | Cruce de clima por aeropuerto incompleto | Limitar el clima a los 30 aeropuertos con más tráfico |
| Riesgo | Fuga de información en el modelo (por ejemplo, usar `DepDelay` para predecir el retraso de llegada) | Usar solo variables conocidas antes de la salida |
| Dependencia | El modelo estrella depende del dataset limpio (F3) y el dashboard depende del modelo estrella (F4) | Plan escalonado (§4) |

### 2.4 ✅ Decisión de alcance: Opción A (aprobada por el equipo)

**Decisión:** se descargan los 132 meses completos y se cargan íntegros en PostgreSQL. El EDA y los modelos se hacen sobre una muestra estratificada por año, mes y aerolínea. El dashboard se alimenta de tablas agregadas.


| Opción | Descripción | Ventaja | Desventaja |
|---|---|---|---|
| **A (recomendada)** | Descargar todo. Cargar todo en PostgreSQL (Docker). Hacer EDA y modelos sobre una **muestra estratificada** (aprox. 1–2 millones de filas). Alimentar el dashboard con **tablas agregadas** (día × aerolínea × aeropuerto) | Cobertura completa y rendimiento manejable | El ETL es más trabajoso |
| B | Limitar el análisis a los 30 aeropuertos con más tráfico | Menor volumen, clima más fácil | Se pierde cobertura nacional |
| C | Muestrear un mes de cada trimestre | Muy ligero | Debilita el análisis estacional |

---

## 3. Definir los objetivos analíticos

### 3.1 Traducción a tareas analíticas

| Objetivo | Tipo de tarea | Técnica |
|---|---|---|
| O1, O3 | Descriptivo / ranking | Agregaciones, tasas, intervalos de confianza |
| O2 | Descriptivo temporal | Series de tiempo, descomposición estacional, pruebas χ² o ANOVA |
| O4 | Correlacional | Correlación (Pearson/Spearman), regresión, análisis por región |
| O5 | Comparativo | Comparación interanual respecto a 2019 |
| O6 | **Clasificación binaria** | Variable objetivo `ArrDel15` (1 si llega con ≥ 15 min de retraso). Se proponen 3 modelos: Regresión Logística, Árbol de Decisión / Random Forest y Gradient Boosting (XGBoost/LightGBM) |

### 3.2 Unidad de análisis, población y horizonte

- **Unidad de análisis:** un vuelo programado (1 fila = 1 vuelo de una aerolínea en una fecha, por número de vuelo y origen).
- **Población:** vuelos domésticos de EE. UU. operados por las aerolíneas obligadas a reportar al BTS entre el 1-ene-2012 y el 31-dic-2022.
- **Horizonte del modelo:** predicción antes de la salida. Solo se usan variables conocidas en ese momento: aerolínea, origen, destino, fecha, hora programada, distancia, festivo, historial de puntualidad y clima pronosticado.

### 3.3 Esquema de validación temporal (propuesta)

| Partición | Años | Motivo |
|---|---|---|
| Entrenamiento | 2012–2018 | Periodo estable |
| Validación | 2019 | Ajuste de hiperparámetros, último año antes de la pandemia |
| Prueba (reservada) | 2022 | Comprobar si el modelo generaliza tras la pandemia |
| Solo descriptivo | 2020–2021 | Anomalía COVID (O5) |

### 3.4 Referencia de comparación y criterios de aceptación

- **Referencia 1 (trivial):** predecir siempre "no retrasado". Tiene alta exactitud pero recall de 0 en la clase de interés.
- **Referencia 2 (regla):** marcar como retrasado si la tasa histórica de retraso de la combinación ruta × franja horaria supera el 30 %.
- **Criterios de aceptación (propuestos):**
  1. Al menos un modelo supera a ambas referencias en **F1 de la clase retrasada** con los datos de prueba de 2022.
  2. AUC-ROC ≥ 0.70 (🔲 ajustar tras el EDA).
  3. Los KPIs del dashboard coinciden con consultas SQL directas a la base (diferencia de 0 %).
  4. Cada objetivo O1–O5 tiene al menos una visualización y un insight documentado.

---

## 4. Plan del proyecto

🔲 Fechas por definir con el calendario del curso. S = semana del proyecto.

| Hito | Semana | Entregables | Responsable principal | Validación |
|---|---|---|---|---|
| H1 · Business Understanding | S1 | Este documento, Canvas, KPIs, requerimientos, preguntas | Data Admin | Revisión del equipo |
| H2 · Datos descargados | S1–S2 | 132 CSV, lookup tables, script de descarga | Data Engineer | Conteo de archivos y filas |
| H3 · Data Understanding | S2–S3 | Inventario, diccionario, EDA, informe de calidad | Data Admin + Data Analyst | Revisión cruzada |
| H4 · Data Preparation | S3–S4 | Scripts ETL, `flights_clean_v1.0`, resumen ETL | Data Engineer + Data Admin | Checklist de calidad |
| H5 · Modelo estrella | S4–S5 | Diagrama, DDL, carga, Docker | BI Analyst + Data Engineer | Consultas de conteo |
| H6 · Modelos y evaluación | S5–S6 | 3 modelos, matriz de confusión, informe | Data Analyst | Criterios §3.4 |
| H7 · Dashboard | S5–S6 | Mockup, dashboard público | BI Analyst | Prueba con stakeholders |
| H8 · Cierre | S7 | Documento CRISP-DM en PDF, repositorio, manual, presentación | Todos (Data Admin consolida) | Ensayo de la presentación |

**Esfuerzo estimado:** unas 6–8 h por persona y semana. El mayor riesgo de tiempo está en H2 y H4 (ETL), así que el Data Engineer debe empezar la descarga en paralelo a la Fase 1.
