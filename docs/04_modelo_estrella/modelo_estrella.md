# Fase 4 — Modelo en estrella

**Granularidad:** una fila de `fact_flights` es un vuelo programado. Base: PostgreSQL 16 en Docker.

![Diagrama físico](../../reports/figures/fase4_modelo_estrella.png)

| Tabla | Filas (2012) | Contenido |
|---|---|---|
| `fact_flights` | 6,096,762 | Retrasos, distancia, duraciones y causas de cada vuelo |
| `dim_airline` | 15 | Aerolíneas |
| `dim_airport` | 313 | Aeropuertos, con coordenadas, región y zona horaria. Se usa dos veces: origen y destino |
| `dim_fecha` | 366 | Calendario y festivos |
| `dim_hora` | 24 | Hora programada de salida y franja |
| `dim_cancelacion` | 5 | Motivo de cancelación (equivale a la lookup `L_CANCELLATION`) |
| `dim_estado` | 6 | Estado del vuelo y categoría de retraso |
| `agg_dashboard` | 416,724 | Resumen por día, aerolínea y aeropuerto de llegada |

## Decisiones

- `airport_id` es el `AirportID` de BTS, que no cambia aunque cambie el código IATA.
- Los minutos se guardan como enteros: con decimales las sumas no cuadraban por redondeo.
- La tabla agregada guarda **sumas y conteos, nunca porcentajes**, para que los KPIs sean correctos con cualquier filtro.

## Archivos

- Creación: [`sql/ddl/01_modelo_estrella.sql`](../../sql/ddl/01_modelo_estrella.sql)
- Carga con `COPY`: [`etl/04_cargar_estrella.py`](../../etl/04_cargar_estrella.py)
- Índices y tabla agregada: [`sql/dml/01_indices_y_vistas.sql`](../../sql/dml/01_indices_y_vistas.sql)
- Validación: [`sql/dml/02_validacion.sql`](../../sql/dml/02_validacion.sql). Las 7 pruebas pasan.

**Pendiente del BI Analyst:** revisar el diseño y sustituir los nombres de aerolíneas por la lookup oficial `L_UNIQUE_CARRIERS`.
