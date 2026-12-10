# Fase 6 — Manual técnico y de operación

## Requisitos

Docker Desktop, Python 3.9 o superior y unos 5 GB libres por año de datos.

## Instalación

Desde la raíz del repositorio:

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp docker/.env.example docker/.env      # y escribe una clave en DB_PASSWORD
docker compose -f docker/docker-compose.yml up -d --wait
```

## Ejecución

```bash
.venv/bin/python etl/01b_importar_clickhouse.py --inicio 2012 --fin 2012
.venv/bin/python etl/02_limpiar_vuelos.py
.venv/bin/python etl/03_eda.py
.venv/bin/python etl/04_cargar_estrella.py
.venv/bin/python etl/05_modelos.py
.venv/bin/python etl/06_dashboard.py
.venv/bin/python etl/07_documento.py
```

La carga de un año tarda unos 6 min; el resto, cerca de 1 min por paso.

## Agregar años

1. Ejecuta el paso 01b con el rango nuevo, o `01_descargar_bts.py` si BTS ya funciona.
2. Repite los demás pasos. Las figuras y métricas se actualizan solas; **los textos de `docs/` no**, hay que revisarlos.
3. Con varios años, `05_modelos.py` necesita llegar hasta 2022. Con otra combinación se detiene y pide definir la partición.
4. Sube `VERSION` en `etl/comun.py` a `v1.0` y anótalo en el changelog.

Con 11 años, los pasos 3 y 5 cargan todo en memoria y 16 GB podrían no bastar; habría que muestrear.

## Dashboard público en Looker Studio

1. Entra en lookerstudio.google.com → Crear → Fuente de datos → **Subir archivo CSV** → `dashboard/datos/agg_dashboard.csv` (56 MB; el límite de subida hay que confirmarlo en Looker).
2. Pon `fecha` como Fecha y `coordenadas` como Latitud, longitud.
3. Crea los campos calculados:

| Campo | Fórmula |
|---|---|
| Puntualidad | `SUM(puntuales) / SUM(vuelos)` |
| % retrasadas | `SUM(leves + moderados + severos) / SUM(completados)` |
| % cancelados | `SUM(cancelados) / SUM(vuelos)` |
| Duración programada | `SUM(min_programados) / SUM(completados)` |
| Duración real | `SUM(min_reales) / SUM(completados)` |

4. Arma los 6 elementos con `dashboard/dashboard.html` como referencia: puntualidad por aerolínea, mapa, distribución, programado y real, rankings y filtros.
5. Compartir → Cualquiera con el enlace puede ver.

## Operación

| Tema | Regla |
|---|---|
| Calidad | `04_cargar_estrella.py` revierte la carga si falla una validación |
| Volumen | Alerta si un mes varía más de 20 % frente al mismo mes del año anterior (salvo 2020) |
| Reentrenamiento | Si el AUC baja más de 0.03 frente al informe |
| Responsables | Datos: Data Administrator · Base: Data Engineer · Dashboard: BI Analyst · Modelo: Data Analyst |
| Detener la base | `docker compose -f docker/docker-compose.yml down` (conserva los datos) |
| Volver atrás | Recuperar la versión anterior en git y repetir los pasos 02 a 06 |
