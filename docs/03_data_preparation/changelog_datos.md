# Changelog de datos

**Proyecto:** Puntualidad aérea en EE. UU. 2012–2022 (Grupo 4)

---

## 1. Versiones publicadas

| Versión | Fecha | Autor | Cambio | Filas | Script |
|---|---|---|---:|---|---|
| `v1.0` | 2026-12-11 | Bernald Paxtor | Versión inicial: 2012–2022, 56 columnas BTS + 6 derivadas, reglas R1–R4 y deduplicación | 67 438 448 | `etl/02_limpiar_vuelos.py` |

---

## 3. Ficha de la versión `v1.0`

| Campo | Valor |
|---|---|
| Dataset | `flights_clean_v1.0` |
| Ubicación | `data/processed/flights_clean_v1.0/anio=YYYY.parquet` |
| Fuente | BTS *Reporting Carrier On-Time Performance (1987–present)* |
| Periodo | 2012-01-01 → 2022-12-31 (132 meses) |
| Granularidad | 1 fila = 1 vuelo programado (operado, cancelado o desviado) |
| Filas | 67 438 448 |
| Columnas | 62 (56 seleccionadas + 6 derivadas) |
| Particiones | 11 archivos Parquet por `anio` (1.91 GB) |
| Script generador | `etl/02_limpiar_vuelos.py` + `etl/columnas.py` |
| Fecha de generación | 2026-12-11 |
| Dato crudo de origen | `data/raw/zip/On_Time_YYYY_MM.zip` + `manifiesto_descargas.csv` (sha256 por archivo) |
| Intermedio | `data/interim/bts_mensual/On_Time_YYYY_MM.parquet` |
| Reglas aplicadas | R1–R4 + deduplicación por clave natural |
| Consumidores | `etl/04_cargar_postgres.py`; notebooks de EDA y modelado |

### 3.1 Columnas derivadas

| Columna | Definición | Regla |
|---|---|---|
| `estado_vuelo` | `operado` / `cancelado` / `desviado` | Derivada de `Cancelled` y `Diverted` |
| `retraso_total` | Minutos de retraso de llegada, adelantos = 0 | R1 |
| `categoria_retraso` | `<15`, `15-29`, `30-59`, `60-119`, `120+` min | R2 (nulo en cancelados/desviados) |
| `franja_salida` | `00-05`, `06-11`, `12-17`, `18-23` | R3, sobre `CRSDepTime` programada |
| `puntual` | 1 si operado y `ArrDel15 = 0`; 0 en cancelados/desviados | R4 (BTS) |
| `outlier_retraso` | 1 si `retraso_total` supera el umbral IQR | Marcado, **no eliminado** |

### 3.2 Conteos por año

| Año | Filas leídas | Duplicados | Operados | Cancelados | Desviados | Puntuales |
|---|---:|---:|---:|---:|---:|---:|
| 2012 | 6 096 762 | 2 | 6 005 379 | 78 862 | 12 519 | 4 990 222 |
| 2013 | 6 369 482 | 1 | 6 259 310 | 96 012 | 14 159 | 4 990 033 |
| 2014 | 5 819 811 | 0 | 5 678 378 | 126 984 | 14 449 | 4 437 850 |
| 2015 | 5 819 079 | 1 | 5 714 008 | 89 883 | 15 187 | 4 650 569 |
| 2016 | 5 617 658 | 1 | 5 538 145 | 65 861 | 13 651 | 4 573 906 |
| 2017 | 5 674 621 | 4 | 5 579 409 | 82 692 | 12 516 | 4 549 937 |
| 2018 | 7 206 195 | 2 | 7 071 812 | 116 539 | 17 842 | 5 719 648 |
| 2019 | 7 422 037 | 2 | 7 268 230 | 134 925 | 18 880 | 5 878 977 |
| 2020 | 4 688 354 | 60 | 4 399 574 | 280 976 | 7 744 | 3 967 654 |
| 2021 | 5 995 397 | 0 | 5 878 220 | 103 060 | 14 117 | 4 867 888 |
| 2022 | 6 729 125 | 0 | 6 532 013 | 181 286 | 15 826 | 5 155 215 |
| **Total** | **67 438 521** | **73** | **65 924 478** | **1 357 080** | **156 890** | **53 781 899** |


### 3.3 Calidad de la versión

| Indicador | Valor | Estado |
|---|---:|---|
| Duplicados por clave de vuelo | 73 (0.0001 %) | Esperado; eliminados conservando el primero |
| Distancia inválida (`Distance <= 0`) | 0 | OK |
| Hora programada inválida | 0 | OK |
| Outliers de retraso marcados | 40 993 (0.06 %) | Marcados, no borrados |
| Nulos en `ArrDelayMinutes` / `DepDelayMinutes` | 1.4 %–6.2 % | Esperado: cancelados, desviados y vuelos sin reporte |
| Nulos en columnas de causas | 78.7 %–90.8 % | Esperado: solo aplican a llegadas ≥ 15 min |
| Causas que no suman el retraso | 3 vuelos | Tolerado y documentado (INC-003) |
| Cancelado y desviado simultáneos | 13 vuelos | **Abierto** (INC-002) |

### 3.4 Incidencias registradas

| ID | Descripción | Causa | Estado | Acción |
|---|---|---|---|---|
| INC-001 | 354 vuelos operados sin `ArrDelay` se cuentan como puntuales en el Parquet | `.fillna(0)` sobre `ArrDel15` en `etl/02` | Abierta | Eliminar el imputado; regenerar `stats_limpieza.csv` |
| INC-002 | 13 vuelos con `cancelado = 1` y `desviado = 1`; la validación los marca `REVISAR` | `desviado` toma `Diverted` sin excluir cancelados | Abierta | `desviado = (Diverted == 1) & (Cancelled == 0)`; añadir `CHECK` en el DDL |
| INC-003 | 3 vuelos cuyas causas no suman el retraso de llegada | Dato de origen BTS | Tolerada | Documentada; no se corrige |
| INC-004 | 73 duplicados en la clave natural | Repeticiones del origen | Resuelta | Se conserva la primera aparición |

---

## 4. Datasets auxiliares y derivados

| Dataset | Versión | Filas | Columnas | Granularidad | Generado por | Fecha |
|---|---|---:|---:|---|---|---|
| `data/interim/dim_fecha.csv` | v1.0 | 4 018 | 12 | 1 fila = 1 día (2012–2022) | `etl/02` | 2026-12-11 |
| `data/processed/stats_limpieza.csv` | v1.0 | 11 | 18 | 1 fila = 1 año | `etl/02` | 2026-12-11 |
| `data/processed/validacion_modelo.csv` | v1.0 | 17 | 4 | 1 fila = 1 prueba | `etl/04` + `docs/04_modelo_estrella/03_validacion.sql` | 2026-12-12 |
| `data/external/L_UNIQUE_CARRIERS.csv` | lookup | 1 781 | 2 | 1 fila = 1 código de aerolínea | `etl/03` | 2026-12-11 |
| `data/external/L_Airport_ID.csv` | lookup | 6 923 | 2 | 1 fila = 1 código de aeropuerto | `etl/03` | 2026-12-11 |
| `data/external/L_CANCELLATION.csv` | lookup | 4 | 2 | 1 fila = 1 motivo de cancelación | `etl/03` | 2026-12-11 |
| `data/external/aeropuertos_lookup.csv` | lookup | 1 325 | — | 1 fila = 1 aeropuerto (lat/lon/TZ/región) | `etl/03` | 2026-12-11 |
| `data/processed/agg_dash_aeropuerto_mes.csv` | v1.0 | 183 036 | 37 | 1 fila = mes × aerolínea × aeropuerto | `etl/04` + `etl/05` | 2026-12-12 |
| `data/processed/agg_dash_patron_horario.csv` | v1.0 | 62 380 | 15 | 1 fila = mes × día × franja × aerolínea | `etl/04` + `etl/05` | 2026-12-12 |
| `data/processed/agg_dash_clima_diario.csv` | v1.0 | 120 476 | 19 | 1 fila = día × aeropuerto | `etl/04` + `etl/06` + `etl/05` | 2026-12-12 |

### 4.1 Estado de la validación (`validacion_modelo.csv`)

| Resultado | Pruebas |
|---|---:|
| `OK` | 15 |
| `REVISAR` | 2 (`Vuelos cancelados y desviados a la vez`, `estado_vuelo no coincide con los indicadores`) |

---

## 5. Reglas de versionado y publicación

1. **MAYOR** sube si cambia el esquema (columnas nuevas, tipos o definiciones).
2. **MENOR** sube si cambian filas o reglas de limpieza sin alterar el esquema.
3. Toda versión nueva requiere:
   - reejecutar `etl/02_limpiar_vuelos.py`;
   - reejecutar `etl/04_cargar_postgres.py` (recarga y validación);
   - `REFRESH MATERIALIZED VIEW` de las tres vistas;
   - reexportar con `etl/05_exportar_agregados.py`;
   - anexar en este changelog la ficha del §3 con conteos reales.
4. Prohibido editar Parquet o CSV de `data/` manualmente.
5. `data/raw/` es inmutable; su integridad se verifica con el `sha256_zip` del manifiesto.
6. Los agregados del dashboard no llevan sufijo de versión: heredan la versión del dataset limpio y se regeneran completos.

---

## 6. Linaje

```text
BTS TranStats (ZIP mensual)
  → data/raw/zip/On_Time_YYYY_MM.zip            (sha256 en manifiesto_descargas.csv)
  → data/interim/bts_mensual/On_Time_YYYY_MM.parquet   (56 columnas)
  → data/processed/flights_clean_v1.0/anio=YYYY.parquet (62 columnas; v1.0)
  → PostgreSQL: fact_flights + dim_*             (etl/04)
  → agg_dash_* (MV) → data/processed/agg_dash_*.csv (etl/05)
  → Google Sheets → Looker Studio
```

---

## 7. Reproducción

```powershell
python etl/01_descargar_bts.py
python etl/02_limpiar_vuelos.py
python etl/03_descargar_lookups.py
python etl/04_cargar_postgres.py
python etl/06_cargar_clima.py
python etl/05_exportar_agregados.py
```
