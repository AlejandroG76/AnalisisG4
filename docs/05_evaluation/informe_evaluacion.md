# Fase 5 — Informe de Evaluación de Modelos

Grupo 4 · Data Analyst · Objetivo O6 / PN-11 · Notebook: `notebooks/05_da_modelos_retraso.ipynb`
Resultados en `models/` · Figuras `reports/figures/fase5_*.png`

## 1. Planteamiento

- **Tarea:** clasificación binaria. Se predice, **antes de la salida**, si un vuelo llegará con 15 minutos o más de retraso (`ArrDel15 = 1`).
- **Variables usadas** (todas conocidas al programar el vuelo): mes, día de la semana, día del mes, indicador de festivo (±3 días alrededor de Acción de Gracias, Navidad y 4 de julio), hora programada de salida y de llegada, distancia, duración programada, aerolínea, origen y destino.
- **Variables excluidas para evitar fuga de datos:** `DepDelay`, `DepDel15`, `TaxiOut`, `TaxiIn`, `WheelsOff`, `WheelsOn`, `ActualElapsedTime`, `AirTime` y las 5 causas de retraso. Todas se conocen solo después de la salida.
- **Partición temporal** con muestreo aleatorio reproducible (`random_state = 42`):

| Conjunto | Años | Vuelos (muestra) | % retrasados |
|---|---|---|---|
| Entrenamiento | 2012–2018 | 600,000 | 19.0 % |
| Validación (para elegir el umbral) | 2019 | 150,000 | 19.4 % |
| Prueba (reservada, se usa una sola vez) | 2021–2022 | 300,000 | 19.3 % |

  2020 se excluyó por ser un año atípico (COVID). La prueba es pospandemia: mide si los patrones aprendidos antes de 2020 se mantienen después.
- **Preprocesamiento** ajustado solo con entrenamiento (Pipeline). Modelo lineal: estandarización + one-hot con `max_categories = 40`, de modo que los aeropuertos poco frecuentes se agrupan en "Otros". Árboles: codificación ordinal.
- **Desbalance:** `class_weight = "balanced"` y un umbral de decisión elegido en validación para maximizar F1.

## 2. Resultados en prueba (2021–2022, 300,000 vuelos)

| Modelo | Exactitud | Precisión (VPP) | Recall (TVP) | Especificidad | F1 | CSI | AUC | Umbral |
|---|---|---|---|---|---|---|---|---|
| 0 Referencia (siempre "a tiempo") | **0.807** | 0.000 | 0.000 | 1.000 | 0.000 | 0.000 | 0.500 | 0.50 |
| 1 Regresión logística | 0.565 | 0.250 | 0.628 | 0.550 | 0.357 | 0.217 | 0.617 | 0.48 |
| 2 Árbol de decisión | 0.520 | 0.241 | **0.693** | 0.479 | 0.357 | 0.218 | 0.628 | 0.46 |
| 3 Random Forest | 0.554 | 0.252 | 0.671 | 0.526 | 0.367 | 0.224 | 0.644 | 0.46 |
| **4 Gradient Boosting** | 0.627 | **0.274** | 0.567 | **0.641** | **0.369** | **0.226** | **0.644** | 0.50 |

**Matriz de confusión del modelo seleccionado (Gradient Boosting):**

|  | Predicho: a tiempo | Predicho: retrasado |
|---|---|---|
| **Real: a tiempo** | VN = 155,375 | FP = 86,865 |
| **Real: retrasado** | FN = 25,005 | VP = 32,755 |

Las matrices de los 5 modelos están en `fase5_matrices_confusion.png` y las curvas ROC en `fase5_curvas_roc.png`.

## 3. Interpretación

- **La exactitud engaña.** El modelo de referencia tiene la mayor exactitud (80.7 %) y no detecta **ningún** retraso. Con un 19 % de vuelos retrasados, la exactitud no sirve para elegir modelo, así que se usaron F1, recall y AUC.
- **Criterio de aceptación de O6: CUMPLE.** Los 4 modelos superan a la referencia en recall y F1.
- **Modelo seleccionado: Gradient Boosting.** Tiene el mejor F1, CSI, precisión y especificidad, y empata en AUC con Random Forest. Además entrena en ~5 s frente a ~10 s de Random Forest. Detecta **57 de cada 100 retrasos reales**, y de cada 100 alertas que emite, 27 son retrasos. Esa precisión es **1.4 veces** la tasa base (19.3 %).
- **Alternativa según la prioridad del negocio:** si importa más no dejar pasar retrasos (recall) que evitar falsas alarmas, el **árbol de decisión** detecta el 69 % de los retrasos, a cambio de más falsas alarmas.
- **Capacidad predictiva moderada (AUC 0.64).** Es un resultado honesto para predecir antes de la salida y sin datos del día: la mayoría de los retrasos los causan eventos que el modelo no ve, como tormentas, el avión anterior retrasado o la congestión puntual. El EDA lo respalda: el clima extremo, el NAS y el avión tardío explican más del 60 % de los minutos de retraso. Un AUC mucho más alto sin estas variables sería señal de fuga de datos.

## 4. ¿Qué variables pesan más? (PN-11)

Según la importancia por permutación (caída del AUC al desordenar cada variable): **hora programada de salida (0.059)**, **mes (0.031)** y **aerolínea (0.028)**, seguidas de origen, destino y hora de llegada. El festivo y la duración programada casi no aportan.
**Esto coincide con el EDA:** el efecto cascada por hora (7.8 % → 25.7 %), la estacionalidad de junio, julio y diciembre, y las diferencias de OTP entre aerolíneas.

## 5. Errores por segmento

- **Por aerolínea:** el modelo funciona mejor con las aerolíneas de mayor tasa de retraso (Allegiant F1 0.51, JetBlue 0.48, Southwest 0.46) y peor con las más puntuales (Hawaiian 0.17, Alaska 0.25, Delta 0.25). Con pocos retrasos que detectar, la mayoría de las alertas resultan falsas.
- **Por mes:** el F1 es más alto en temporada alta (julio 0.45, agosto 0.44, diciembre 0.42) que en otoño (noviembre 0.30). El recall baja a ~0.37–0.42 entre septiembre y noviembre.
- **Conclusión:** el modelo aprende sobre todo **cuándo y dónde sube el riesgo** (patrones estructurales), no los eventos puntuales de un vuelo concreto.

## 6. Comparación con los objetivos del Business Understanding

| Objetivo | Resultado | Estado |
|---|---|---|
| O1 Aeropuertos con más retrasos | Top 10 identificado. En 4 de los 5 primeros, la causa dominante es el avión tardío (red de Southwest). En EWR, la congestión | Cumplido |
| O2 Patrones estacionales | Picos en junio, julio y diciembre y en la tarde-noche; diferencia significativa (χ², p < 0.001); Navidad es la peor semana | Cumplido |
| O3 Desempeño de aerolíneas | Ranking 2012–2022: HA, DL, 9E y AS las mejores; G4, B6 y F9 las peores | Cumplido |
| O4 Clima y geografía | Cuantificado con `WeatherDelay` (4–6 %) y NAS (~22 %). Sin datos meteorológicos externos | Parcial |
| O5 COVID-19 | Caída al 28 % del volumen (mayo 2020); recuperación del ~90 % a 2022; OTP 2020 = 90.2 % | Cumplido |
| O6 Anticipar retrasos | Supera a la referencia (F1 0.37 vs. 0; AUC 0.64) | Cumplido con capacidad moderada |

**Coherencia con el dashboard:** los KPIs anuales de `reports/tablas/f2_kpis_por_anio.csv` (por ejemplo, OTP 2019 = 80.9 % y 2022 = 78.9 %) constituyen la referencia contra la cual se validan los indicadores del dashboard.

## 7. Revisión del proceso y limitaciones

- **Reproducible:** semilla fija, partición temporal documentada, transformaciones dentro de un Pipeline y modelo guardado en `models/mejor_modelo.joblib`.
- **Sin fuga de datos:** solo se usaron variables disponibles antes de la salida, y el preprocesamiento se ajustó solo con entrenamiento.
- **Limitaciones:** el modelo no tiene clima ni estado del día; trabaja sobre una muestra (1.05 M de vuelos) y no sobre los 67 M; y el entrenamiento es anterior a la pandemia (*data drift*).

## 8. Decisión y próximos pasos

**Decisión:** el modelo **no se recomienda como sistema de alerta individual** porque su precisión es del 27 %. Sí es útil como **indicador de riesgo** para planificar por franja horaria, mes, aerolínea y aeropuerto, junto con el dashboard. Se recomienda una **nueva iteración** antes de cualquier despliegue.

## 9. Lista de mejoras futuras

1. **Integrar el clima diario por aeropuerto** (NOAA): pronóstico de precipitación, nieve y viento para el día del vuelo (PN-08).
2. **Agregar el historial reciente:** % de retraso de la ruta, la aerolínea y el aeropuerto en los 7 a 30 días previos (*target encoding* temporal).
3. **Modelar la cadena del avión** con `Tail_Number`: posición del vuelo en la rotación diaria y retraso del tramo anterior (en un escenario de predicción cercano a la salida).
4. **Reentrenar incluyendo 2021–2022** y monitorear la deriva de los datos y el F1 mes a mes.
5. **Ajustar el umbral según el costo de negocio** de un falso positivo frente a un falso negativo.
6. Probar XGBoost o LightGBM con búsqueda de hiperparámetros y entrenar con más datos.
