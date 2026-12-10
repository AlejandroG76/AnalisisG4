# Fase 2 — Informe de calidad de datos

**Datos:** 6,096,762 vuelos de 2012. Detalle por mes en `reports/validacion_limpieza.csv`; nulos por campo en el [diccionario](diccionario_datos.md).

## Hallazgos por prioridad

| Prioridad | Hallazgo | Impacto | Tratamiento |
|---|---|---|---|
| **Alta** | La cobertura es de 1 año y no de 11 | No se puede medir tendencia ni COVID (O5) | Añadir los años restantes; los scripts ya lo permiten |
| **Alta** | La copia guarda `0` donde BTS deja vacío | 91,381 cancelados y desviados figuraban como puntuales | Nulos recuperados con 7 reglas (`etl/01b_importar_clickhouse.py`) |
| Media | 14,979 vuelos sin matrícula (0.25 %) | Ninguno en los KPIs | Se dejan nulos |
| Media | Adelantos de llegada de hasta 411 min | Improbables, probable error de registro | Se conservan; los KPIs recortan los adelantos a 0 |
| Baja | 1 vuelo con duración programada inválida | Despreciable | Se excluye solo de los modelos |
| Baja | 1 clave natural repetida (fecha, aerolínea, vuelo, origen y hora) | Despreciable | Se conserva: las filas no son idénticas |

## Pruebas

| Prueba | Resultado |
|---|---|
| Filas duplicadas | 0 |
| Filas antes y después de limpiar | Iguales en los 12 meses |
| `ArrDel15` coincide con `ArrDelay` ≥ 15 | 100 % |
| Las causas suman el retraso en vuelos retrasados | 100 % |
| Distancia mayor que 0 | 100 % |
| Hora de llegada calculada por UTC igual a la publicada | 99.99 % o más cada mes |
| Enero frente al [reporte del DOT](https://www.transportation.gov/briefing-room/airline-time-performance-cancellation-rate-january-improve-last-year) | 83.75 % y 83.7 % de puntualidad |

## Nulos esperados

- Sin datos de llegada en cancelados y desviados: 1.5 % de las filas.
- Sin causas de retraso cuando el vuelo llegó con menos de 15 min de retraso.
- Sin datos de desvío ni de regreso a puerta en los vuelos normales.

## Valores atípicos

Con la regla del rango intercuartílico, 8.74 % de las llegadas superan 34.5 min de retraso y 0.25 % se adelantan más de 41.5 min. **No se eliminan:** los retrasos largos son justo lo que se estudia.

## Disponibilidad de los campos para predecir

Solo se conocen antes de salir: aerolínea, ruta, fecha, hora y duración programadas y distancia. Retrasos, taxi, duración real y causas **no** pueden usarse en el modelo.
