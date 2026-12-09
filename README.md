# Proyecto Integrador CRISP-DM — Puntualidad Aérea en EE. UU. (2012–2022)

**Curso:** Introducción al Análisis de Datos · **Grupo 4** · **Fuente:** BTS TranStats — *Reporting Carrier On-Time Performance (1987–present)*

Solución analítica completa (CRISP-DM) sobre 11 años de vuelos domésticos de EE. UU.: limpieza y ETL, modelo en estrella en PostgreSQL (Docker), análisis exploratorio, modelos de clasificación de retrasos y dashboard público.

## Equipo y roles

| Rol | Integrante | Responsabilidades |
|---|---|---|
| Data Administrator | _(nombre)_ | Depuración, diccionario de datos, metadatos, versionado, gobierno de datos. Lidera la documentación CRISP-DM |
| BI Analyst | _(nombre)_ | Modelo dimensional, KPIs, mockups/wireframes, dashboard, validación con stakeholders |
| Data Analyst | _(nombre)_ | EDA, análisis descriptivo y correlacional, modelos, insights y conclusiones |
| Data Engineer | _(nombre)_ | Docker + PostgreSQL, modelo estrella en SQL, pipelines ETL |

## Estructura del repositorio

```
├── data/                    # NO se versiona en git (ver .gitignore)
│   ├── raw/                 # ZIP originales de BTS sin tocar + manifiesto_descargas.csv
│   ├── external/            # Lookup tables BTS, aeropuertos FAA, clima, festivos
│   ├── interim/             # bts_mensual/On_Time_YYYY_MM.parquet (56 columnas) y otros intermedios
│   └── processed/           # Dataset final limpio (versionado: flights_clean_vX.Y.parquet)
├── docs/                    # Documentación CRISP-DM, una carpeta por fase
│   ├── 00_gobierno_datos.md
│   ├── 01_business_understanding/
│   ├── 02_data_understanding/
│   ├── 03_data_preparation/
│   ├── 04_modelo_estrella/
│   ├── 05_evaluation/
│   └── 06_deployment/
├── etl/                     # Scripts Python: descarga, limpieza, transformación, carga
├── sql/
│   ├── ddl/                 # CREATE TABLE del modelo estrella
│   └── dml/                 # Carga (COPY/INSERT) y consultas de validación
├── notebooks/               # EDA y modelado (NN_autor_tema.ipynb)
├── models/                  # Modelos entrenados y métricas
├── dashboard/               # Mockups, enlace y capturas del dashboard
├── docker/                  # docker-compose y configuración de la base
└── reports/figures/         # Gráficos exportados para el documento final
```

## Estado por fase

| Fase | Peso | Estado |
|---|---|---|
| 1. Business Understanding | 10% | 🟡 Borrador |
| 2. Data Understanding | 15% | ⚪ Pendiente |
| 3. Data Preparation | 20% | ⚪ Pendiente |
| 4. Modelo en Estrella | 20% | ⚪ Pendiente |
| 5. Evaluation | — | ⚪ Pendiente |
| 6. Deployment / Dashboard | 15% | ⚪ Pendiente |
| Análisis final e insights | 20% | ⚪ Pendiente |

## Cómo contribuir

Lee [docs/00_gobierno_datos.md](docs/00_gobierno_datos.md) antes del primer commit: convenciones de nombres, ramas, versionado de datos y checklist de calidad.

_El manual técnico de instalación se completará en la Fase 6._
