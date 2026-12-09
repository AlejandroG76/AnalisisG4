# Gobierno de Datos y Convenciones del Proyecto

**Responsable:** Data Administrator · **Versión:** 1.0 · **Aplica a:** todo el equipo

## 1. Principios

1. **Los datos crudos nunca se modifican.** `data/raw/` es de solo lectura; toda transformación genera un archivo nuevo en `interim/` o `processed/`.
2. **Todo es reproducible.** Si un dato se transformó, existe un script en `etl/` o `sql/` que lo hace. Nada de ediciones manuales en Excel.
3. **Todo dato tiene linaje.** Cada dataset en `processed/` indica de qué fuentes y de qué script viene (ver §5).
4. **Una sola fuente de verdad.** Las definiciones de KPIs y campos viven en el diccionario de datos; dashboard, SQL y notebooks usan esas mismas definiciones.

## 2. Convenciones de nombres

| Elemento | Convención | Ejemplo |
|---|---|---|
| ZIP crudos BTS | `data/raw/zip/On_Time_YYYY_MM.zip` | `On_Time_2015_07.zip` |
| Mes extraído (columnas seleccionadas) | `data/interim/bts_mensual/On_Time_YYYY_MM.parquet` | `On_Time_2015_07.parquet` |
| Columnas (después de limpiar) | `snake_case`, español para derivadas | `retraso_llegada`, `es_festivo` |
| Tablas SQL | `fact_` / `dim_` + sustantivo | `fact_flights`, `dim_airport` |
| Claves | `<entidad>_id` (PK subrogada) | `airline_id`, `fecha_id` |
| `fecha_id` | entero `YYYYMMDD` | `20150704` |
| Scripts ETL | `NN_verbo_objeto.py` | `01_descargar_bts.py`, `02_limpiar_vuelos.py` |
| Notebooks | `NN_rol_tema.ipynb` | `02_da_eda_retrasos.ipynb` |
| Figuras | `faseN_tema.png` | `fase2_distribucion_retrasos.png` |

## 3. Flujo de trabajo en Git

- Rama `main`: siempre estable; solo se fusiona por Pull Request revisado por **otra persona**.
- Ramas de trabajo: `rol/tema`, por ejemplo `de/etl-descarga`, `da/eda`, `bi/modelo-estrella`, `adm/diccionario`.
- Commits en español, en imperativo y con prefijo de fase: `[F2] Agrega diccionario de datos inicial`.
- Los datos no se suben a git. Se comparten por _(Google Drive / OneDrive: definir enlace)_ y se documentan en el inventario de fuentes.

## 4. Versionado de datasets

Formato `flights_clean_vMAYOR.MENOR.parquet`:
- **MAYOR** sube cuando cambia el esquema (se agregan o quitan columnas, o cambia una definición).
- **MENOR** sube cuando se corrigen filas o se ajustan reglas de limpieza sin cambiar el esquema.

Cada versión se registra en `docs/03_data_preparation/changelog_datos.md`:

| Versión | Fecha | Autor | Cambio | Filas | Script |
|---|---|---|---|---|---|

## 5. Metadatos mínimos por dataset

Todo archivo en `processed/` debe tener esta ficha en el changelog o en el inventario: fuente(s), periodo cubierto, número de filas y columnas, granularidad (por ejemplo, "1 fila = 1 vuelo"), script generador con su versión, fecha de generación y reglas de filtrado aplicadas.

## 6. Checklist de calidad (antes de publicar una versión)

- [ ] Conteo de filas por año contra el conteo crudo (diferencia explicada)
- [ ] Sin duplicados en la clave del vuelo (`FlightDate + Reporting_Airline + Flight_Number + Origin`)
- [ ] % de nulos por columna documentado; nulos esperados (por ejemplo, retrasos en vuelos cancelados) separados de los inesperados
- [ ] Rangos válidos: horas entre 0000 y 2400, `Distance > 0`, retrasos dentro de límites razonables (outliers marcados, no borrados)
- [ ] Integridad referencial: todo código de aeropuerto o aerolínea existe en su lookup table
- [ ] Sin fuga de información: las variables para predecir solo usan datos disponibles antes de la salida

## 7. Matriz RACI

R = Responsable · A = Aprueba · C = Consultado · I = Informado

| Entregable | Data Admin | BI Analyst | Data Analyst | Data Engineer |
|---|---|---|---|---|
| Business Understanding | A/R | C | C | I |
| Inventario y diccionario de datos | A/R | C | C | C |
| EDA y visualizaciones | C | C | A/R | I |
| Informe de calidad | A/R | I | C | C |
| Pipeline ETL y scripts | C | I | C | A/R |
| Diseño del modelo estrella | C | A/R | I | C |
| SQL y Docker | C | C | I | A/R |
| Modelos y evaluación | C | I | A/R | C |
| Dashboard | C | A/R | C | C |
| Documento CRISP-DM final | A/R | C | C | C |
| Repositorio y manual técnico | A | I | I | R |
