# Proyecto Integrador CRISP-DM — Puntualidad Aérea en EE. UU. (2012–2022)

**Curso:** Introducción al Análisis de Datos · **Grupo 4** · **Fuente:** BTS TranStats

Solución analítica completa (CRISP-DM) sobre 11 años de vuelos domésticos de EE. UU.: limpieza y ETL, modelo en estrella en PostgreSQL (Docker), análisis exploratorio, modelos de clasificación de retrasos y dashboard público.

## Equipo y roles

| Rol | Integrante | Responsabilidades |
|---|---|---|
| Data Administrator | Erwin Alejandro Garcia Barrera | Depuración, diccionario de datos, metadatos, versionado, gobierno de datos. Lidera la documentación CRISP-DM |
| BI Analyst | Bryan Vladimir Hernandez del Cid | Modelo dimensional, KPIs, mockups/wireframes, dashboard, validación con stakeholders |
| Data Analyst | Wilson Eduardo Perez Echeverria | EDA, análisis descriptivo y correlacional, modelos, insights y conclusiones |
| Data Engineer | Bernald Renato Pastor Peren | Docker + PostgreSQL, modelo estrella en SQL, pipelines ETL |

## Entregables

| Documento | Link |
|---| -- |
|Documento CRISP-DM| docs/Business Understanding.pdf docs/Canvas Data Product.pdf docs/Informe.pdf|
|Modelo en estrella (Diagrama - SQL)||
|Dataset limpio|
|Dashboard en Looker Studio|https://datastudio.google.com/reporting/42852183-0750-4330-a7e9-df895f1b9998|
|Presentación final|docs/PresentacionCasoVuelos.pptx.pdf|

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
