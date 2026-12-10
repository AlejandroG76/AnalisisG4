# Fase 5 — Informe de evaluación

## Conclusión

El mejor modelo, **Random Forest, supera a las referencias pero no alcanza la meta de AUC (0.63 frente a 0.70)**. Sirve para ordenar vuelos por riesgo, no para avisar vuelo por vuelo. **Decisión propuesta: nueva iteración, sin pasar a producción.**

## Diseño

- **Objetivo:** predecir, antes de salir, si un vuelo llegará con 15 min o más de retraso.
- **Datos:** vuelos completados de 2012. Entrenamiento enero–agosto (muestra de 800,000), validación septiembre–octubre y prueba noviembre–diciembre (967,322 vuelos).
- **Cambio respecto al plan:** se planeó entrenar con 2012–2018 y probar con 2022. Se adaptó por tener un solo año.
- **Variables:** hora, día, festivo, distancia, duración programada e historial de retraso por aerolínea, ruta y aeropuerto.
- El umbral y el modelo se eligieron en validación. Se hizo una primera corrida que tenía una fuga de información en el historial y se corrigió.

## Resultados en prueba

| Modelo | Precisión | Recall | F1 | AUC | Exactitud |
|---|---|---|---|---|---|
| Ref.: siempre "a tiempo" | 0.00 | 0.00 | 0.00 | 0.50 | 0.82 |
| Ref.: siempre "retrasado" | 0.18 | 1.00 | 0.30 | 0.50 | 0.18 |
| Ref.: ruta y franja con más de 30 % | 0.30 | 0.13 | 0.18 | — | 0.79 |
| Regresión logística | 0.23 | 0.56 | 0.328 | 0.616 | 0.60 |
| **Random Forest (elegido)** | **0.24** | **0.54** | **0.335** | **0.628** | **0.62** |
| Gradient Boosting | 0.24 | 0.54 | 0.333 | 0.622 | 0.62 |

![Matrices de confusión](../../reports/figures/fase5_matrices_confusion.png)

- **Aciertos y errores:** detecta 54 % de los retrasos, pero 3 de cada 4 alertas son falsas.
- **La exactitud engaña:** decir siempre "a tiempo" acierta 82 % y no sirve de nada.
- **Dónde sí aporta:** en el 10 % de vuelos con más riesgo se retrasó 31.4 %; en el 10 % con menos, 8.2 %.
- Los tres modelos rinden casi igual, señal de que el límite está en los datos y no en el algoritmo.

![Importancia](../../reports/figures/fase5_importancia.png)

## Criterios de aceptación

| Criterio | Resultado |
|---|---|
| F1 mayor que las referencias | Cumple, por poco margen frente a "siempre retrasado" (0.335 y 0.300) |
| AUC de 0.70 o más | **No cumple** (0.628) |
| KPIs del dashboard iguales a la base | Cumple: totales idénticos |
| Visualización e insight por objetivo | Cumple O1–O3; O4 parcial (falta clima); **O5 no cumple** (falta 2019–2022) |

## Objetivos de negocio

| Objetivo | Respuesta con 2012 |
|---|---|
| O1 Aeropuertos | San Francisco y Newark: 28 % de llegadas retrasadas |
| O2 Estacionalidad | Julio y diciembre son los peores; el riesgo se triplica de las 5 h a las 20 h |
| O3 Aerolíneas | De 93.4 % (Hawaiian) a 76.9 % (ExpressJet y American) |
| O4 Causas | 41 % por avión anterior tarde; clima extremo 4 % |
| O5 COVID | Sin datos |
| O6 Predicción | Modelo modesto: AUC 0.63 |

## Recomendaciones

1. **Proteger las primeras salidas del día**, porque el retraso se arrastra al siguiente vuelo del avión.
2. **Dar más margen en julio, en diciembre y desde las 17 h.**
3. **San Francisco y Newark:** tratar la congestión con el sistema aéreo, no solo con las aerolíneas.

## Mejoras futuras

1. Añadir 2013–2022 y repetir con la partición original.
2. Integrar el clima pronosticado, la mejora con más potencial.
3. Usar la matrícula para seguir si el avión viene retrasado (predicción a pocas horas de salir).
4. Añadir la congestión: vuelos programados por aeropuerto y hora.
5. Estimar el costo de cada tipo de error para elegir el umbral.
