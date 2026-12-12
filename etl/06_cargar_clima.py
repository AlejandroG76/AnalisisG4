"""06 · Clima diario en PostgreSQL desde NOAA GHCN-Daily (Fase 4 · RA-07).

Fuente elegida de las dos que especifica el proyecto (business_understanding
§2.1): GHCN-Daily de NOAA — dominio público, sin API key y sin dependencias
extra (la alternativa era Meteostat).

Para los 30 aeropuertos con más tráfico según `fact_flights`:
  1. Localiza estaciones GHCN cercanas al aeropuerto (las WBAN/USW del propio
     aeropuerto cubren los EE. UU. principales). Si la más cercana no trae
     datos del periodo (p. ej. una estación clausurada), prueba las siguientes.
  2. Descarga su archivo `.dly` a `data/external/ghcn/` (caché reutilizable).
  3. Extrae PRCP/SNOW/TMIN/TMAX/AWND y convierte unidades:
       precipitacion_mm = PRCP/10 · nieve_mm = SNOW · temp_min_c = TMIN/10
       temp_max_c = TMAX/10 · viento_medio_kmh = AWND/10 × 3.6
  4. COPY masivo a `fact_clima_diario` y REFRESH de `agg_dash_clima_diario`.

Requisitos previos:
  * `etl/04_cargar_postgres.py` ya ejecutado (necesita dim_airport con
    latitud/longitud — aeropuertos_lookup.csv — y la MV ya creada).
  * Un aeropuerto top-30 sin coordenadas o sin estación con datos se salta con
    aviso (no detiene la carga).

Uso (desde la raíz del repo):
    python etl/06_cargar_clima.py               # 2012-2022 (periodo del proyecto)
    python etl/06_cargar_clima.py --desde 2013 --hasta 2013
"""

import argparse
import io
import math
import os
import sys
import time
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

try:
    import psycopg2
except ImportError:
    sys.exit("Falta psycopg2-binary: pip install psycopg2-binary")

RAIZ = Path(__file__).resolve().parent.parent
DIR_GHCN = RAIZ / "data" / "external" / "ghcn"

URL_ESTACIONES = "https://www.ncei.noaa.gov/pub/data/ghcn/daily/ghcnd-stations.txt"
URL_DLY = "https://www.ncei.noaa.gov/pub/data/ghcn/daily/all/{id_estacion}.dly"

# elemento GHCN -> (columna de fact_clima_diario, factor de conversión)
ELEMENTOS = {
    "PRCP": ("precipitacion_mm", 0.1),
    "SNOW": ("nieve_mm", 1.0),
    "TMIN": ("temp_min_c", 0.1),
    "TMAX": ("temp_max_c", 0.1),
    "AWND": ("viento_medio_kmh", 0.36),
}
COLUMNAS = ["fecha_id", "airport_id"] + [c for c, _ in ELEMENTOS.values()]

CONN = dict(
    host=os.environ.get("PGHOST", "localhost"),
    port=int(os.environ.get("PGPORT") or "5432"),
    dbname=os.environ.get("PGDATABASE", "grupo4"),
    user=os.environ.get("PGUSER", "grupo4"),
    password=os.environ.get("PGPASSWORD", "grupo4"),
)


def descargar(url, destino, intentos=4):
    """Descarga con reintentos; escribe a .part y renombra al final."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    temporal = destino.with_suffix(".part")
    for intento in range(1, intentos + 1):
        try:
            with urllib.request.urlopen(url, timeout=120) as resp, open(temporal, "wb") as f:
                while True:
                    bloque = resp.read(1 << 20)
                    if not bloque:
                        break
                    f.write(bloque)
            temporal.rename(destino)
            return
        except Exception as e:  # noqa: BLE001
            if intento == intentos:
                raise RuntimeError(f"No se pudo descargar {url}: {e}") from e
            time.sleep(5 * intento)


def leer_estaciones():
    """Estaciones de EE. UU. del inventario GHCN: id, latitud, longitud."""
    ruta = DIR_GHCN / "ghcnd-stations.txt"
    if not ruta.exists():
        print("↓ inventario de estaciones GHCN…")
        descargar(URL_ESTACIONES, ruta)
    filas = []
    for linea in ruta.read_text(encoding="ascii", errors="replace").splitlines():
        if linea[:2] == "US":
            filas.append((linea[:11], float(linea[12:20]), float(linea[21:30])))
    return pd.DataFrame(filas, columns=["estacion", "lat", "lon"])


def elegir_estacion(estaciones, lat, lon):
    """Hasta 6 candidatas: las estaciones WBAN (USW) a menos de 50 km ordenadas
    por distancia (suelen ser la del propio aeropuerto y traen todos los
    elementos), y después las 3 más cercanas del resto."""
    rad = math.pi / 180.0
    dx = (estaciones["lon"] - lon) * np.cos((lat + estaciones["lat"]) / 2 * rad)
    dy = estaciones["lat"] - lat
    dist = 111.195 * np.sqrt(dx * dx + dy * dy)  # equirectangular, en km
    t = pd.DataFrame({"estacion": estaciones["estacion"].values, "dist": dist.values})
    t = t.sort_values("dist")
    usw_cerca = t[t["estacion"].str.startswith("USW") & (t["dist"] <= 50)]
    resto = t[~t["estacion"].isin(usw_cerca["estacion"])].head(3)
    return pd.concat([usw_cerca, resto]).head(6)


def parsear_dly(ruta, desde, hasta):
    """Extrae los 5 elementos de un .dly GHCN a DataFrame fecha_id + medidas.

    Formato de ancho fijo: id(11) año(4) mes(2) elemento(4) + 31 grupos de
    valor(5) mflag(1) qflag(1) sflag(1). Valores -9999 (faltante) o con
    qflag no blanco (sin pasar control de calidad) quedan NULL.
    """
    por_dia = {}
    with open(ruta, encoding="ascii", errors="replace") as f:
        for linea in f:
            if len(linea) < 21:
                continue
            anio = int(linea[11:15])
            if not (desde <= anio <= hasta):
                continue
            elem = linea[17:21]
            if elem not in ELEMENTOS:
                continue
            columna, factor = ELEMENTOS[elem]
            mes = int(linea[15:17])
            for dia in range(31):
                trozo = linea[21 + dia * 8:21 + dia * 8 + 8]
                if len(trozo) < 8 or trozo[6] != " ":
                    continue
                valor = int(trozo[:5])
                if valor == -9999:
                    continue
                por_dia.setdefault(anio * 10000 + mes * 100 + dia + 1, {})[columna] = valor * factor
    if not por_dia:
        return pd.DataFrame(columns=COLUMNAS)
    df = pd.DataFrame.from_dict(por_dia, orient="index")
    df.index.name = "fecha_id"
    df = df.reset_index()
    df.insert(1, "airport_id", np.nan)
    for c, _ in ELEMENTOS.values():
        if c not in df.columns:
            df[c] = np.nan
    return df[COLUMNAS]


def copiar(cursor, tabla, columnas, df):
    """COPY masivo de un DataFrame (escapes correctos vía CSV)."""
    buffer = io.StringIO()
    df[list(columnas)].to_csv(buffer, index=False, header=False)
    buffer.seek(0)
    cursor.copy_expert(
        f"COPY {tabla} ({', '.join(columnas)}) FROM STDIN WITH (FORMAT csv)", buffer
    )
    return len(df)


def top30(cursor):
    """Los 30 aeropuertos con más tráfico (salidas + llegadas) de fact_flights."""
    cursor.execute("""
        SELECT ap.airport_id, ap.codigo_iata, ap.latitud, ap.longitud
        FROM dim_airport ap
        JOIN (
            SELECT airport_id, sum(n) AS trafico FROM (
                SELECT origin_airport_id AS airport_id, count(*) AS n
                FROM fact_flights GROUP BY 1
                UNION ALL
                SELECT destination_airport_id, count(*) FROM fact_flights GROUP BY 1
            ) v GROUP BY airport_id
        ) t USING (airport_id)
        WHERE ap.latitud IS NOT NULL AND ap.longitud IS NOT NULL
        ORDER BY t.trafico DESC
        LIMIT 30
    """)
    aeropuertos = cursor.fetchall()

    cursor.execute("SELECT codigo_iata FROM dim_airport WHERE latitud IS NULL")
    sin_coord = [r[0] for r in cursor.fetchall()]
    if sin_coord:
        print(f"⚠ aeropuertos sin coordenadas (sin clima): {', '.join(sin_coord)}")
    return aeropuertos


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--desde", type=int, default=2012)
    p.add_argument("--hasta", type=int, default=2022)
    args = p.parse_args()
    dias_esp = (args.hasta - args.desde + 1) * 365  # umbral de cobertura aceptable

    conn = psycopg2.connect(**CONN)
    try:
        with conn.cursor() as cur:
            print("→ Top 30 aeropuertos por tráfico (fact_flights)…")
            aeropuertos = top30(cur)
            if not aeropuertos:
                sys.exit("No hay aeropuertos con coordenadas en dim_airport: "
                         "¿corrió etl/04 con aeropuertos_lookup.csv?")
            print(f"✓ {len(aeropuertos)} aeropuertos con coordenadas")

            print("→ Estaciones GHCN…")
            estaciones = leer_estaciones()
            print(f"✓ {len(estaciones):,} estaciones de EE. UU. en el inventario")

            partes, sin_datos = [], []
            for airport_id, iata, lat, lon in aeropuertos:
                elegida = None
                for est, dist in elegir_estacion(estaciones, float(lat), float(lon)) \
                        .itertuples(index=False, name=None):
                    ruta_dly = DIR_GHCN / f"{est}.dly"
                    if not ruta_dly.exists():
                        try:
                            descargar(URL_DLY.format(id_estacion=est), ruta_dly)
                        except RuntimeError as e:
                            print(f"   ⚑ {est} no se pudo descargar ({e}); siguiente")
                            continue
                    df = parsear_dly(ruta_dly, args.desde, args.hasta)
                    if len(df) >= dias_esp * 0.5:
                        elegida = (est, dist, df)
                        break
                    print(f"   ⚑ {est} sin datos {args.desde}-{args.hasta}: "
                          "estación clausurada u otra causa; se prueba la siguiente")
                if elegida is None:
                    sin_datos.append(iata)
                    print(f"✗ {iata}: ninguna estación cercana con datos del periodo")
                    continue
                est, dist, df = elegida
                df["airport_id"] = airport_id
                partes.append(df)
                print(f"✓ {iata}: estación {est} a {dist:.1f} km — "
                      f"{len(df):,} días con datos ({args.desde}-{args.hasta})")

            if not partes:
                sys.exit("Ningún aeropuerto obtuvo clima — revisa el periodo o la red")

            clima = pd.concat(partes, ignore_index=True)
            for c in COLUMNAS[2:]:
                clima[c] = pd.to_numeric(clima[c]).round(1)
            clima["fecha_id"] = clima["fecha_id"].astype("Int64")
            clima["airport_id"] = clima["airport_id"].astype("Int64")

            print(f"→ COPY a fact_clima_diario ({len(clima):,} filas)…")
            cur.execute("TRUNCATE fact_clima_diario")
            copiar(cur, "fact_clima_diario", COLUMNAS, clima)
            print("→ REFRESH agg_dash_clima_diario…")
            cur.execute("REFRESH MATERIALIZED VIEW agg_dash_clima_diario")
            cur.execute("SELECT COUNT(*) FROM agg_dash_clima_diario")
            print(f"\n✓ agg_dash_clima_diario: {cur.fetchone()[0]:,} filas")
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    if sin_datos:
        print(f"⚠ aeropuertos sin clima ({len(sin_datos)}): {', '.join(sin_datos)}")
    print("Listo. La vista clima del dashboard ya tiene datos (etl/05 la exporta).")


if __name__ == "__main__":
    main()
