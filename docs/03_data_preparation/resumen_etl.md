# Fase 3 — Resumen de transformaciones (ETL)

| Paso | Script | Entrada | Salida |
|---|---|---|---|
| 1 | `01_descargar_bts.py` o `01b_importar_clickhouse.py` | BTS o su copia | `data/interim/bts_mensual/` |
| 2 | `02_limpiar_vuelos.py` | Parquet mensual | `data/processed/flights_clean_v0.1/` |
| 3 | `03_eda.py` | Dataset limpio | Figuras, métricas y diccionario |
| 4 | `04_cargar_estrella.py` | Dataset limpio | PostgreSQL y `dashboard/datos/` |
| 5 | `05_modelos.py` | Dataset limpio | Modelos y métricas |
| 6 | `06_dashboard.py` | Tabla agregada | `dashboard/dashboard.html` |

## Transformaciones del paso 2

| Transformación | Regla |
|---|---|
| Duplicados | Se eliminan las filas idénticas (no hubo) |
| Zonas horarias | Hora local a UTC según el aeropuerto de origen. Llegada = salida UTC + duración programada |
| `retraso_total` | Minutos de llegada tarde, con mínimo 0. No se suma el de salida: ya está contenido en el de llegada |
| `categoria_retraso` | A tiempo (<15), Leve (15–44), Moderado (45–119), Severo (120+), Sin llegada regular |
| `estado_vuelo` | Completado, Cancelado, Desviado |
| `semana`, `trimestre`, `es_festivo` | Semana ISO, trimestre y festivo federal |
| `franja_horaria` | Madrugada 0–5, Mañana 6–11, Tarde 12–17, Noche 18–23 |

El script se detiene si un mes pierde filas, repite identificadores o tiene retrasos incoherentes.

**Pendiente:** integrar el clima (actividad 5 del enunciado).
