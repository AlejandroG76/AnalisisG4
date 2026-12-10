# Fase 2 — Inventario de fuentes

| Fuente | Propietario | Contenido | Cobertura usada | Método y fecha | Estado |
|---|---|---|---|---|---|
| [Reporting Carrier On-Time Performance](https://www.transtats.bts.gov/DL_SelectFields.aspx?gnoyr_VQ=FGJ&QO_fu146_anzr=b0-gvzr) | BTS, Departamento de Transporte de EE. UU. | Fuente original, un registro por vuelo, actualización mensual | — | `etl/01_descargar_bts.py` | El servidor cerró todas las conexiones el 2026-12-10 |
| [Copia pública en ClickHouse](https://clickhouse.com/docs/get-started/sample-datasets/ontime) | ClickHouse | Copia de la anterior, del 2022-05-29, un CSV por año | 2012 (6,096,762 vuelos) | `etl/01b_importar_clickhouse.py`, 2026-12-10 | En uso |
| Paquete `airportsdata` | Comunidad | Coordenadas y zona horaria por aeropuerto | 313 aeropuertos | pip | En uso; ISN (cerrado en 2019) se añadió a mano |
| Paquete `holidays` | Comunidad | Festivos federales de EE. UU. | 2012 | pip | En uso |
| BTS Lookup Tables | BTS | Nombres oficiales de aerolíneas y motivos | — | Manual | **Pendiente**: mismo servidor que BTS. Se usan nombres provisionales (`etl/comun.py`) |
| Clima diario (NOAA o Meteostat) | NOAA / Meteostat | Lluvia, nieve y viento por aeropuerto | — | Por definir | **Pendiente** |

La huella sha256 y el número de filas de cada mes están en `data/raw/manifiesto_clickhouse.csv`.

```mermaid
flowchart LR
  BTS[BTS TranStats] -.no responde.-> M
  BTS --> CH[Copia ClickHouse] --> M[Parquet mensual] --> L[flights_clean]
  AP[airportsdata] --> L
  HO[holidays] --> L
  L --> PG[(PostgreSQL: estrella)] --> AG[agg_dashboard] --> DB[Dashboard]
  L --> ML[Modelos]
```
