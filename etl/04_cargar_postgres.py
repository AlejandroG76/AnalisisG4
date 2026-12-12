"""04 · Carga del modelo estrella OFICIAL en PostgreSQL (Fase 4 · RA-09/RA-10).

Carga las dimensiones y `fact_flights` desde `data/processed/flights_clean_v1.0/`
según el modelo del grupo (`04_modelo_estrella`), y ejecuta:
  - `docs/04_modelo_estrella/02_indices_y_dashboard.sql`  (índices + 3 vistas materializadas del dashboard)
  - `docs/04_modelo_estrella/03_validacion.sql`           (evidencia de aceptación; se guarda en CSV)

Carga masiva con COPY (rápida incluso para los ~62 millones de vuelos). Detalles
del modelo que afectan la carga:
  * `dim_hora` y `dim_cancelacion` las crea y puebla el propio DDL (catálogos fijos).
  * `dim_airline.airline_id` es IDENTITY: se mapea leyendo la BD tras la carga.
  * `dim_airport` se enriquece con `L_Airport_ID` (nombre oficial),
    `aeropuertos_lookup.csv` (lat/lon/zona_horaria de OpenFlights) y la región
    derivada del estado (objetivo O4).
  * `fact_flights` guarda horas UTC: la salida se convierte con la zona horaria del
    aeropuerto de ORIGEN y la llegada se calcula sumando el tiempo programado/real
    transcurrido (evita la ambigüedad de la fecha de llegada en vuelos nocturnos).
  * `retraso_total` y `categoria_retraso` son GENERATED: la base los calcula
    (R1 y R2 en PostgreSQL); el COPY no los incluye.
  * `min_*` quedan NULL cuando el retraso de llegada es < 15 min (regla BTS).
  * `dim_fecha.periodo_festivo` (ventana ±3 días de Acción de Gracias, Navidad
    y 4 de julio, como el EDA) viene de etl/02; si el CSV es de una versión
    anterior, se calcula al vuelo.
  * El nombre de aeropuerto sigue la prioridad L_Airport_ID > OpenFlights >
    sintético "ciudad (IATA)"; con las dos lookups caídas usa el sintético
    (pd.NA, no None: fillna(None) lanza ValueError).

Prerrequisitos:
  1. `docker compose -f docker/docker-compose.yml up -d`. Docker crea el DDL solo
     la 1.ª vez (volumen vacío); si el volumen venía del modelo anterior este
     script lo detecta y aplica `docs/04_modelo_estrella/01_modelo_estrella.sql` por su cuenta
     (para un borrado total de la BD: `down -v` y `up -d`)
  2. `python etl/02_limpiar_vuelos.py` y `python etl/03_descargar_lookups.py`
  3. `pip install -r requirements.txt`

Uso (desde la raíz del repo):
    python etl/04_cargar_postgres.py                 # todo: dims + fact + MVs + validación
    python etl/04_cargar_postgres.py --solo-dims     # solo dimensiones (prueba rápida)
    python etl/04_cargar_postgres.py --anio 2012     # carga un año de hechos
"""

import argparse
import importlib
import io
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

try:
    import psycopg2
except ImportError:
    sys.exit("Falta psycopg2-binary: pip install psycopg2-binary")

sys.path.insert(0, str(Path(__file__).resolve().parent))
# La ventana de festivos (±3 días) vive en etl/02: una sola fuente de verdad
# para dim_fecha.periodo_festivo, igual que en el EDA (PN-04).
_limpieza = importlib.import_module("02_limpiar_vuelos")
periodo_festivo_de_fecha = _limpieza.periodo_festivo_de_fecha

RAIZ = Path(__file__).resolve().parent.parent
DIR_LIMPIO = RAIZ / "data" / "processed" / "flights_clean_v1.0"
DIR_EXTERNAL = RAIZ / "data" / "external"
DIM_FECHA_CSV = RAIZ / "data" / "interim" / "dim_fecha.csv"
SQL_DIR = RAIZ / "docs" / "04_modelo_estrella"
SQL_DDL = SQL_DIR / "01_modelo_estrella.sql"
SQL_DASH = SQL_DIR / "02_indices_y_dashboard.sql"
SQL_VALIDA = SQL_DIR / "03_validacion.sql"
EVIDENCIA = RAIZ / "data" / "processed" / "validacion_modelo.csv"

CONN = dict(
    host=os.environ.get("PGHOST", "localhost"),
    port=int(os.environ.get("PGPORT") or "5432"),
    dbname=os.environ.get("PGDATABASE", "grupo4"),
    user=os.environ.get("PGUSER", "grupo4"),
    password=os.environ.get("PGPASSWORD", "grupo4"),
)

# Sin flight_id (IDENTITY), retraso_total ni categoria_retraso (GENERATED: los
# calcula PostgreSQL) — ver 01_modelo_estrella.sql del grupo.
COLUMNAS_FACT = [
    "fecha_id", "airline_id", "origin_airport_id", "destination_airport_id",
    "hora_salida_id", "hora_llegada_id", "cancelacion_id",
    "numero_vuelo", "matricula", "estado_vuelo",
    "salida_programada_utc", "salida_real_utc",
    "llegada_programada_utc", "llegada_real_utc",
    "salida_retrasada", "llegada_retrasada", "cancelado", "desviado",
    "retraso_salida", "retraso_llegada",
    "duracion_programada", "duracion_real", "tiempo_aire",
    "taxi_salida", "taxi_llegada", "distancia",
    "min_aerolinea", "min_clima", "min_nas", "min_seguridad", "min_avion_previo",
]

DIAS = ["lunes", "martes", "miercoles", "jueves", "viernes", "sabado", "domingo"]
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
         "agosto", "septiembre", "octubre", "noviembre", "diciembre"]

# Regiones del censo EE. UU. (objetivo O4); el DA puede remapear en el dashboard.
REGIONES = {}
for estados, region in [
    (("CT", "MA", "ME", "NH", "RI", "VT", "NJ", "NY", "PA"), "Noreste"),
    (("IL", "IN", "MI", "OH", "WI", "IA", "KS", "MN", "MO", "NE", "ND", "SD"), "Medio Oeste"),
    (("DE", "FL", "GA", "MD", "NC", "SC", "VA", "DC", "WV", "AL", "KY", "MS", "TN",
      "AR", "LA", "OK", "TX"), "Sur"),
    (("AZ", "CO", "ID", "MT", "NM", "NV", "UT", "WY", "AK", "CA", "HI", "OR", "WA"), "Oeste"),
    (("PR", "VI", "GU", "MP", "AS", "TT"), "Territorios"),
]:
    REGIONES.update({e: region for e in estados})

# cancelacion_id del catálogo fijo del DDL: 0=N, 1=A, 2=B, 3=C, 4=D
MOTIVO_ID = {"A": 1, "B": 2, "C": 3, "D": 4}

# Nombres oficiales de las aerolíneas más frecuentes (respaldo si la lookup falla).
NOMBRES_AEROLINEAS = {
    "WN": "Southwest Airlines Co.", "DL": "Delta Air Lines Inc.",
    "AA": "American Airlines Inc.", "UA": "United Air Lines Inc.",
    "OO": "SkyWest Airlines Inc.", "B6": "JetBlue Airways",
    "AS": "Alaska Airlines Inc.", "NK": "Spirit Air Lines",
    "F9": "Frontier Airlines Inc.", "G4": "Allegiant Air",
    "HA": "Hawaiian Airlines Inc.", "MQ": "Envoy Air",
    "9E": "Endeavor Air Inc.", "YX": "Republic Airline",
    "YV": "Mesa Airlines Inc.", "EV": "ExpressJet Airlines Inc.",
    "US": "US Airways Inc.", "VX": "Virgin America",
    "FL": "AirTran Airways Corporation", "ZW": "Air Wisconsin Airlines Corp",
}


def copiar(cursor, tabla, columnas, df):
    """COPY masivo de un DataFrame (escapes correctos vía CSV)."""
    buffer = io.StringIO()
    df[list(columnas)].to_csv(buffer, index=False, header=False)
    buffer.seek(0)
    cursor.copy_expert(
        f"COPY {tabla} ({', '.join(columnas)}) FROM STDIN WITH (FORMAT csv)", buffer
    )
    return len(df)


def leer_lookup(nombre):
    """Lee data/external/<nombre>.csv tolerando codificación (BTS usa latin-1 en
    L_Airport_ID); devuelve None con aviso si es HTML (portada de BTS) o ilegible."""
    ruta = DIR_EXTERNAL / f"{nombre}.csv"
    if not ruta.exists():
        return None
    try:
        crudo = ruta.read_bytes()
        inicio = crudo[:2048].lstrip(b"\xef\xbb\xbf \t\r\n")
        if inicio[:1] == b"<" or b"<html" in inicio[:400].lower():
            print(f"⚠ lookup {nombre}: el archivo es HTML, no CSV (una descarga previa"
                  f" de BTS devolvió la portada). Se ignora y la carga continúa.\n"
                  f"   Para reintentarlo: python etl/03_descargar_lookups.py --forzar")
            return None
        try:
            texto = crudo.decode("utf-8-sig")
        except UnicodeDecodeError:
            texto = crudo.decode("latin-1")
        return pd.read_csv(io.StringIO(texto), dtype="string")
    except Exception as e:  # noqa: BLE001
        print(f"⚠ lookup {nombre} ilegible; se sigue sin ella ({e})")
        return None


def generar_dim_fecha():
    """Fallback: calendario 2012-2022 con nombre_mes y semana ISO (si falta el CSV)."""
    try:
        import holidays as lib_holidays
        festivos = lib_holidays.US(years=range(2012, 2023))
    except ImportError:
        print("⚠ 'holidays' no instalado: es_festivo quedará en False")
        festivos = {}
    fechas = pd.date_range("2012-01-01", "2022-12-31", freq="D")
    dim = pd.DataFrame({"fecha": fechas})
    dim["fecha_id"] = dim["fecha"].dt.strftime("%Y%m%d").astype(int)
    dim["anio"] = dim["fecha"].dt.year
    dim["trimestre"] = dim["fecha"].dt.quarter
    dim["mes"] = dim["fecha"].dt.month
    dim["nombre_mes"] = dim["mes"].map(dict(enumerate(MESES, start=1)))
    dim["semana"] = dim["fecha"].dt.isocalendar().week.astype(int)
    dim["dia_mes"] = dim["fecha"].dt.day
    dim["dia_semana"] = dim["fecha"].dt.dayofweek + 1  # BTS: 1=lunes … 7=domingo
    dim["nombre_dia"] = dim["dia_semana"].map(dict(enumerate(DIAS, start=1)))
    dim["es_fin_semana"] = dim["dia_semana"].isin([6, 7])
    dim["es_festivo"] = dim["fecha"].dt.date.isin(set(festivos))
    dim["nombre_festivo"] = [festivos.get(d, "") for d in dim["fecha"].dt.date]
    dim["periodo_festivo"] = [periodo_festivo_de_fecha(d) for d in dim["fecha"].dt.date]
    return dim.drop(columns=["fecha"])


# ---------------------------------------------------------------- dimensiones

def _anio_de(ruta):
    """Año del nombre del archivo: 'anio=2012.parquet' (processed) o
    'On_Time_2012_01' (interim)."""
    n = Path(ruta).stem
    return int(n.split("=")[1] if "=" in n else n.split("_")[2])


def cargar_dimensiones(cursor, archivos):
    # --- dim_fecha (dim_hora y dim_cancelacion las puebla el DDL) ---
    if DIM_FECHA_CSV.exists():
        dim = pd.read_csv(DIM_FECHA_CSV)
    else:
        print("⚠ falta data/interim/dim_fecha.csv: se genera al vuelo "
              "(mejor: re-ejecuta etl/02_limpiar_vuelos.py)")
        dim = generar_dim_fecha()
    dim["nombre_festivo"] = dim["nombre_festivo"].fillna("")
    if "periodo_festivo" not in dim.columns:
        # dim_fecha.csv generado antes de etl/02 v2 (H-1): se calcula al vuelo
        # con la misma ventana ±3 días que el EDA (PN-04).
        print("⚠ dim_fecha.csv sin periodo_festivo (etl/02 antiguo): se calcula "
              "al vuelo; regenera el CSV con etl/02_limpiar_vuelos.py")
        dim["periodo_festivo"] = [
            periodo_festivo_de_fecha(d) for d in pd.to_datetime(
                dim["fecha_id"].astype(str), format="%Y%m%d").dt.date]
    dim["fecha"] = pd.to_datetime(dim["fecha_id"].astype(str), format="%Y%m%d").dt.date
    copiar(cursor, "dim_fecha",
           ["fecha_id", "fecha", "anio", "trimestre", "mes", "nombre_mes", "semana",
            "dia_mes", "dia_semana", "nombre_dia", "es_fin_semana", "es_festivo",
            "nombre_festivo", "periodo_festivo"], dim)

    # --- dim_airline y dim_airport (valores distintos por archivo; pocos cientos) ---
    aer_partes, aerop_partes = [], []
    for a in archivos:
        d = pd.read_parquet(a, columns=[
            "Reporting_Airline", "DOT_ID_Reporting_Airline",
            "OriginAirportID", "Origin", "OriginCityName", "OriginState",
            "DestAirportID", "Dest", "DestCityName", "DestState"])
        aer_partes.append(d[["Reporting_Airline", "DOT_ID_Reporting_Airline"]]
                          .drop_duplicates("Reporting_Airline"))
        for pref in ("Origin", "Dest"):
            aerop_partes.append(
                d[[f"{pref}AirportID", pref, f"{pref}CityName", f"{pref}State"]]
                .drop_duplicates(f"{pref}AirportID")
                .set_axis(["bts_id", "codigo_iata", "ciudad", "estado"], axis=1))

    aer = (pd.concat(aer_partes, ignore_index=True)
               .drop_duplicates("Reporting_Airline")
               .sort_values("Reporting_Airline")
               .reset_index(drop=True)
               .rename(columns={"Reporting_Airline": "codigo_aerolinea",
                                "DOT_ID_Reporting_Airline": "dot_id"}))
    lookup = leer_lookup("L_UNIQUE_CARRIERS")
    if lookup is not None and {"Code", "Description"} <= set(lookup.columns):
        nombres = dict(zip(lookup["Code"].str.strip(), lookup["Description"]))
        aer["nombre_aerolinea"] = aer["codigo_aerolinea"].map(nombres).fillna(aer["codigo_aerolinea"])
    else:
        aer["nombre_aerolinea"] = (aer["codigo_aerolinea"].map(NOMBRES_AEROLINEAS)
                                   .fillna(aer["codigo_aerolinea"]))
        print("⚠ sin L_UNIQUE_CARRIERS válida: se usan los nombres de respaldo de etl/04")
    aer["nombre_aerolinea"] = aer["nombre_aerolinea"].str.slice(0, 120)
    copiar(cursor, "dim_airline", ["codigo_aerolinea", "dot_id", "nombre_aerolinea"], aer)

    aerop = (pd.concat(aerop_partes, ignore_index=True)
                 .drop_duplicates("bts_id")
                 .sort_values("bts_id")
                 .reset_index(drop=True))
    nombre = None  # nombre OpenFlights (si hay lookup de coordenadas)
    coords = leer_lookup("aeropuertos_lookup")  # iata,nombre,ciudad,…,lat,lon,zona_horaria
    nombres_oficiales = None
    lk_air = leer_lookup("L_Airport_ID")  # Code=airport_id, Description="Ciudad, ST: Nombre"
    if lk_air is not None and {"Code", "Description"} <= set(lk_air.columns):
        # "Ciudad, ST: Nombre del aeropuerto" -> la parte tras ':' es el nombre oficial
        nombres_oficiales = dict(zip(
            lk_air["Code"].str.strip().astype("string"),
            lk_air["Description"].str.split(":").str[-1].str.strip()))
    if coords is not None and {"iata", "nombre", "ciudad", "lat", "lon",
                               "zona_horaria"} <= set(coords.columns):
        mapa = {r.iata: (r.nombre, r.ciudad, r.lat, r.lon, r.zona_horaria)
                for r in coords.itertuples()}
        falta = (None,) * 5
        nombre = aerop["codigo_iata"].map(lambda i: mapa.get(i, falta)[0])
        ciudad_alt = aerop["codigo_iata"].map(lambda i: mapa.get(i, falta)[1])
        aerop["ciudad"] = aerop["ciudad"].fillna(ciudad_alt)
        aerop["latitud"] = aerop["codigo_iata"].map(lambda i: mapa.get(i, falta)[2])
        aerop["longitud"] = aerop["codigo_iata"].map(lambda i: mapa.get(i, falta)[3])
        aerop["zona_horaria"] = aerop["codigo_iata"].map(lambda i: mapa.get(i, falta)[4])
    else:
        print("⚠ sin aeropuertos_lookup: lat/long/zona_horaria quedarán NULL "
              "(sin zona horaria no se pueden convertir las horas a UTC)")
        aerop["latitud"] = None
        aerop["longitud"] = None
        aerop["zona_horaria"] = None
    # nombre: oficial BTS (L_Airport_ID) > OpenFlights > sintético.
    # pd.NA (y no None): fillna(None) lanza ValueError, y aquí puede llegar
    # vacío si tanto L_Airport_ID como aeropuertos_lookup fallaron.
    aerop["nombre_aeropuerto"] = (
        aerop["bts_id"].astype("string").map(nombres_oficiales or {})
        .fillna(nombre if coords is not None else pd.NA)
        .fillna(aerop["ciudad"].fillna("") + " (" + aerop["codigo_iata"].fillna("?") + ")"))
    aerop["region"] = aerop["estado"].map(REGIONES).fillna("Otro")
    aerop["ciudad"] = aerop["ciudad"].fillna(aerop["codigo_iata"])
    dim_aeropuerto = pd.DataFrame({
        "airport_id": aerop["bts_id"],
        "codigo_iata": aerop["codigo_iata"],
        "nombre_aeropuerto": aerop["nombre_aeropuerto"].str.slice(0, 150),
        "ciudad": aerop["ciudad"].str.slice(0, 100),
        "estado": aerop["estado"],
        "region": aerop["region"],
        "latitud": aerop["latitud"],
        "longitud": aerop["longitud"],
        "zona_horaria": aerop["zona_horaria"],
    })
    copiar(cursor, "dim_airport",
           ["airport_id", "codigo_iata", "nombre_aeropuerto", "ciudad", "estado",
            "region", "latitud", "longitud", "zona_horaria"],
           dim_aeropuerto)

    # mapeo clave natural -> surrogate de dim_airline (IDENTITY: orden de inserción)
    aer_map = dict(zip(aer["codigo_aerolinea"], range(1, len(aer) + 1)))
    return aer_map, aerop


# ---------------------------------------------------------------------- hechos

def _hhmm(serie):
    """Serie 'hhmm' (string BTS) -> (hora Int64, minuto Int64, cambio_dia Int64).
    La hora 2400 (fin del día en BTS) cuenta como medianoche del día siguiente."""
    t = pd.to_numeric(serie, errors="coerce")
    hora = (t // 100).astype("Float64")
    cambio_dia = (hora == 24).fillna(False).astype("int8")  # NA (sin hora) -> sin cambio
    hora = hora.where(hora != 24, 0).astype("Int64")
    minuto = (t % 100).astype("Int64")
    return hora, minuto, cambio_dia


def _a_utc(naive, zonas):
    """Convierte datetime64 naive a UTC por grupos de zona horaria ( DST correcto).
    Horas inexistentes (cambio de primavera) quedan NaT; las ambiguas toman la
    primera ocurrencia. Sin zona -> NaT (NULL)."""
    out = pd.Series(pd.NaT, index=naive.index, dtype="datetime64[ns, UTC]")
    for tz in pd.unique(zonas.dropna()):
        try:
            m = zonas == tz
            out[m] = (naive[m]
                      .dt.tz_localize(tz, ambiguous=True, nonexistent="NaT")
                      .dt.tz_convert("UTC"))
        except Exception as e:  # noqa: BLE001
            print(f"⚠ tz {tz} inválida ({e}); esas horas quedan NULL")
    return out


def _fecha_hora(fechas, hora, minuto, cambio_dia):
    """datetime64 naive = fecha + hhmm (con 2400 -> +1 día); NaT si falta la hora."""
    seg = (hora.astype("Float64") * 3600 + minuto.astype("Float64") * 60
           + cambio_dia.astype("Float64") * 86400)
    out = pd.Series(pd.NaT, index=fechas.index, dtype="datetime64[ns]")
    m = seg.notna()
    out[m] = fechas[m] + pd.to_timedelta(seg[m].astype("float64"), unit="s")
    return out


def cargar_hechos(cursor, aer_map, aerop, anio=None):
    archivos = sorted(DIR_LIMPIO.glob("anio=*.parquet"))
    if anio:
        archivos = [a for a in archivos if f"anio={anio}" in str(a)]

    # zona horaria por airport_id (para la conversión a UTC de la SALIDA)
    tz_aerop = aerop.set_index("bts_id")["zona_horaria"].astype("string").to_dict()

    total = 0
    for archivo in archivos:
        df = pd.read_parquet(archivo)

        h_sal, m_sal, d_sal = _hhmm(df["CRSDepTime"])
        h_lle, m_lle, _ = _hhmm(df["CRSArrTime"])
        h_dep, m_dep, d_dep = _hhmm(df["DepTime"])

        zonas = df["OriginAirportID"].map(tz_aerop).astype("object")
        sal_prog_naive = _fecha_hora(df["FlightDate"], h_sal, m_sal, d_sal)
        sal_real_naive = _fecha_hora(df["FlightDate"], h_dep, m_dep, d_dep)
        sal_prog = _a_utc(sal_prog_naive, zonas)
        sal_real = _a_utc(sal_real_naive, zonas)

        f = pd.DataFrame({
            "fecha_id": df["FlightDate"].dt.strftime("%Y%m%d").astype(int),
            "airline_id": df["Reporting_Airline"].map(aer_map),
            "origin_airport_id": df["OriginAirportID"],
            "destination_airport_id": df["DestAirportID"],
            "hora_salida_id": h_sal.fillna(0),   # NOT NULL: sin CRS -> 0 (casi imposible en BTS)
            "hora_llegada_id": h_lle.fillna(0),
            "cancelacion_id": (df["CancellationCode"].str.strip()
                               .map(MOTIVO_ID).fillna(0).astype("int")),
            "numero_vuelo": df["Flight_Number_Reporting_Airline"],
            "matricula": df["Tail_Number"].str.slice(0, 10),
            "estado_vuelo": np.select(
                [df["Cancelled"] == 1, df["Diverted"] == 1],
                ["Cancelado", "Desviado"], default="Operado"),
            # UTC: salida con tz del ORIGEN; llegada = salida + tiempo transcurrido
            "salida_programada_utc": sal_prog,
            "salida_real_utc": sal_real,
            "llegada_programada_utc": sal_prog + pd.to_timedelta(
                pd.to_numeric(df["CRSElapsedTime"], errors="coerce"), unit="m"),
            "llegada_real_utc": sal_real + pd.to_timedelta(
                pd.to_numeric(df["ActualElapsedTime"], errors="coerce"), unit="m"),
            "salida_retrasada": df["DepDel15"],
            "llegada_retrasada": df["ArrDel15"],
            "cancelado": df["Cancelled"],
            "desviado": df["Diverted"],
            "retraso_salida": df["DepDelay"],       # con signo (adelantos < 0)
            "retraso_llegada": df["ArrDelay"],       # con signo; R1/R2 las calcula la BD
            "duracion_programada": df["CRSElapsedTime"],
            "duracion_real": df["ActualElapsedTime"],
            "tiempo_aire": df["AirTime"],
            "taxi_salida": df["TaxiOut"],
            "taxi_llegada": df["TaxiIn"],
            "distancia": df["Distance"],
        })
        # min_*: NULL si el retraso de llegada es < 15 min (regla BTS, nota del modelo)
        del15 = pd.to_numeric(df["ArrDel15"], errors="coerce")
        for col, origen in [("min_aerolinea", "CarrierDelay"),
                            ("min_clima", "WeatherDelay"),
                            ("min_nas", "NASDelay"),
                            ("min_seguridad", "SecurityDelay"),
                            ("min_avion_previo", "LateAircraftDelay")]:
            v = pd.to_numeric(df[origen], errors="coerce")
            f[col] = v.where(del15 == 1)

        # columnas enteras -> Int64 (COPY a SMALLINT/INT rechaza "53.0"; NaN -> NULL)
        enteras = [c for c in COLUMNAS_FACT
                   if c not in ("matricula", "estado_vuelo") and not c.endswith("_utc")]
        for c in enteras:
            f[c] = pd.to_numeric(f[c], errors="coerce").round(0).astype("Int64")

        n = copiar(cursor, "fact_flights", COLUMNAS_FACT, f)
        total += n
        sin_tz = int(zonas.isna().sum())
        utc_null = int(sal_prog.isna().sum())
        print(f"✓ fact_flights {archivo.stem}: {n:,} filas "
              f"(sin zona horaria: {sin_tz:,}; salida UTC nula: {utc_null:,})")
        del df, f
    return total


# --------------------------------------------------------------- dash + evidencia

def preparar_tablas(cursor):
    """Deja la carga lista para re-ejecutar: quita MVs/índices y vacía dims y hechos
    (TRUNCATE instantáneo incluso con 62 M de filas; RESTART IDENTITY vuelve
    airline_id/flight_id a 1, así el orden de inserción es determinista).

    Además GARANTIZA el DDL: si el volumen de Docker venía del modelo anterior
    (los init de /docker-entrypoint-initdb.d solo corren con el volumen vacío)
    o el DDL quedó aplicado a medias, crea aquí el modelo estrella completo
    ejecutando docs/04_modelo_estrella/01_modelo_estrella.sql en vez de fallar con
    UndefinedTable en el TRUNCATE."""
    cursor.execute("""
        DROP MATERIALIZED VIEW IF EXISTS agg_dash_aeropuerto_mes, agg_dash_patron_horario,
                                 agg_dash_clima_diario;
        DROP INDEX IF EXISTS ix_flights_fecha, ix_flights_airline, ix_flights_origen,
                         ix_flights_destino;
    """)
    # Si falta UNA tabla del modelo el TRUNCATE fallaría: se comprueban todas.
    tablas = ("dim_fecha", "dim_hora", "dim_cancelacion", "dim_airline",
              "dim_airport", "fact_flights", "fact_clima_diario")
    cursor.execute("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")
    existentes = {fila[0] for fila in cursor.fetchall()}
    faltan = sorted(set(tablas) - existentes)
    if faltan:
        if not SQL_DDL.exists():
            sys.exit(f"Faltan tablas del modelo ({', '.join(faltan)}) y no encuentro "
                     f"{SQL_DDL}: haz 'docker compose -f docker/docker-compose.yml "
                     "down -v && docker compose -f docker/docker-compose.yml up -d' "
                     "o aplica el DDL a mano")
        print(f"⚠ Faltan tablas del modelo ({', '.join(faltan)}): se recrea el DDL "
              f"({SQL_DDL.name}). El volumen de Docker venía del modelo anterior "
              "(los init de Docker solo corren con el volumen vacío).")
        cursor.execute(f"DROP TABLE IF EXISTS {', '.join(tablas)} CASCADE")
        cursor.execute(SQL_DDL.read_text(encoding="utf-8"))
    # Catálogos fijos por si el DDL quedó aplicado a medias (CREATE sí, INSERT no)
    cursor.execute("SELECT COUNT(*) FROM dim_hora")
    if cursor.fetchone()[0] == 0:
        cursor.execute("""
            INSERT INTO dim_hora (hora_id, etiqueta, franja_horaria, franja_orden)
            SELECT h, lpad(h::text, 2, '0') || ':00-' || lpad(h::text, 2, '0') || ':59',
                   (ARRAY['Madrugada','Mañana','Tarde','Noche'])[h / 6 + 1], h / 6 + 1
            FROM generate_series(0, 23) AS h
            ON CONFLICT DO NOTHING
        """)
    cursor.execute("SELECT COUNT(*) FROM dim_cancelacion")
    if cursor.fetchone()[0] == 0:
        cursor.execute("""
            INSERT INTO dim_cancelacion VALUES
              (0, 'N', 'No aplica'), (1, 'A', 'Aerolínea'), (2, 'B', 'Clima'),
              (3, 'C', 'Sistema aéreo (NAS)'), (4, 'D', 'Seguridad')
            ON CONFLICT DO NOTHING
        """)
    # CASCADE vacía también fact_clima_diario (FK a dims); el clima de RA-07
    # se recarga después con etl/06_cargar_clima.py.
    cursor.execute("TRUNCATE TABLE dim_fecha, dim_airline, dim_airport, fact_flights"
                   " RESTART IDENTITY CASCADE")


def crear_dashboards(cursor):
    """Ejecuta docs/04_modelo_estrella/02_indices_y_dashboard.sql (índices + 3 MV), idempotente:
    primero suelta índices/MV previos y luego reconstruye con los datos actuales."""
    cursor.execute("""
        DROP MATERIALIZED VIEW IF EXISTS agg_dash_aeropuerto_mes, agg_dash_patron_horario,
                                 agg_dash_clima_diario;
        DROP INDEX IF EXISTS ix_flights_fecha, ix_flights_airline, ix_flights_origen,
                         ix_flights_destino;
    """)
    cursor.execute(Path(SQL_DASH).read_text(encoding="utf-8"))


def validar_modelo(cursor):
    """docs/04_modelo_estrella/03_validacion.sql: cada fila debe decir OK; se guarda como evidencia
    (criterio de aceptación 3) en data/processed/validacion_modelo.csv."""
    cursor.execute(Path(SQL_VALIDA).read_text(encoding="utf-8"))
    filas = cursor.fetchall()
    print("\nValidación del modelo (03_validacion.sql):")
    for prueba, esperado, obtenido, resultado in filas:
        print(f"  {resultado:7s} {prueba}: esperado={esperado}, obtenido={obtenido}")
    revisar = [r for r in filas if r[3] != "OK"]
    if revisar:
        print(f"\n⚠ {len(revisar)} prueba(s) en REVISAR: hallazgo de CALIDAD DE DATOS "
              "que reportar (no un error del ETL). Revisa el CSV de evidencia.")
    evid = pd.DataFrame(filas, columns=["prueba", "esperado", "obtenido", "resultado"])
    EVIDENCIA.parent.mkdir(parents=True, exist_ok=True)
    evid.to_csv(EVIDENCIA, index=False)
    print(f"Evidencia guardada: {EVIDENCIA}")
    return len(revisar)


def validaciones(cursor, total):
    cursor.execute("SELECT COUNT(*) FROM fact_flights")
    n = cursor.fetchone()[0]
    print(f"\nValidación: fact_flights = {n:,} filas en BD (cargadas esta corrida: {total:,})")
    cursor.execute("""
        SELECT d.anio, COUNT(*) FROM fact_flights f
        JOIN dim_fecha d ON d.fecha_id = f.fecha_id GROUP BY d.anio ORDER BY d.anio
    """)
    print("Vuelos por año (cruza con el manifiesto de descarga):")
    for anio, k in cursor.fetchall():
        print(f"  {anio}: {k:,}")
    cursor.execute("SELECT COUNT(*) FROM agg_dash_aeropuerto_mes")
    print(f"agg_dash_aeropuerto_mes: {cursor.fetchone()[0]:,} filas")
    cursor.execute("SELECT COUNT(*) FROM agg_dash_patron_horario")
    print(f"agg_dash_patron_horario: {cursor.fetchone()[0]:,} filas")
    cursor.execute("SELECT COUNT(*) FROM agg_dash_clima_diario")
    print(f"agg_dash_clima_diario: {cursor.fetchone()[0]:,} filas "
          "(se llena con etl/06_cargar_clima.py · RA-07)")


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--anio", type=int, default=None, help="carga solo ese año de hechos")
    p.add_argument("--solo-dims", action="store_true", help="carga solo dimensiones")
    args = p.parse_args()

    archivos = sorted(DIR_LIMPIO.glob("anio=*.parquet"))
    if not archivos:
        sys.exit("No hay datos limpios: corre etl/02_limpiar_vuelos.py primero")

    conn = psycopg2.connect(**CONN)
    try:
        with conn.cursor() as cur:
            print("→ Preparando tablas (idempotente: se recargan desde cero)…")
            preparar_tablas(cur)
            conn.commit()
            print(f"→ Cargando dimensiones ({len(archivos)} año(s) en processed/)…")
            aer_map, aerop = cargar_dimensiones(cur, archivos)
            conn.commit()
            print(f"   dims: {len(aer_map)} aerolíneas, {len(aerop)} aeropuertos "
                  f"({int(aerop['zona_horaria'].notna().sum())} con zona horaria)")
            if not args.solo_dims:
                print("→ Cargando hechos con COPY…")
                total = cargar_hechos(cur, aer_map, aerop, args.anio)
                conn.commit()
                print("→ Índices + vistas materializadas del dashboard "
                      "(docs/04_modelo_estrella/02_indices_y_dashboard.sql)…")
                crear_dashboards(cur)
                conn.commit()
                validaciones(cur, total)
                n_revisar = validar_modelo(cur)
        conn.close()
    except Exception:
        conn.close()
        raise
    print("\nListo. Siguiente: exportar las MVs a Google Sheets (etl/05) → Looker Studio.")


if __name__ == "__main__":
    main()
