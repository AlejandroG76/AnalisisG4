"""01b · Importa la copia pública de BTS en ClickHouse (alternativa a 01_descargar_bts.py).

Se usa porque transtats.bts.gov no responde. La copia es del 2022-05-29, trae un CSV por año
y 2022 está INCOMPLETO. Genera los mismos parquet mensuales que 01_descargar_bts.py.

Problema de la copia: donde BTS deja vacío, ClickHouse escribió 0. Sin corregirlo, un vuelo
cancelado figura con ArrDel15 = 0 (puntual) e infla los KPIs. Reglas para recuperar los nulos:
  R1  DepTime = 0 (la medianoche en BTS es 2400)  -> sin datos de salida
  R2  WheelsOff vacío                             -> TaxiOut nulo
  R3  WheelsOn vacío                              -> TaxiIn y ArrTime nulos
  R4  Cancelado o desviado                        -> sin retraso de llegada ni duración real
  R5  Llegada sin 15+ min de retraso              -> causas de retraso nulas (no aplican)
  R6  FirstDepTime = 0                            -> sin datos de regreso a puerta
  R7  Campos de desvío                            -> nulos cuando no aplican

Uso (desde la raíz del repo):
    .venv/bin/python etl/01b_importar_clickhouse.py --inicio 2012 --fin 2012 --meses 1
"""

import argparse
import csv
import importlib.util
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
from columnas import COLUMNAS_SELECCIONADAS, DTYPES  # noqa: E402

# El nombre del módulo empieza por número, así que no admite un import normal.
_spec = importlib.util.spec_from_file_location("bts", AQUI / "01_descargar_bts.py")
bts = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bts)

DIR_CRUDO = bts.RAIZ / "data" / "raw" / "clickhouse"
MANIFIESTO = bts.RAIZ / "data" / "raw" / "manifiesto_clickhouse.csv"
URL = "https://clickhouse-public-datasets.s3.amazonaws.com/ontime/csv_by_year/{anio}.csv.gz"

TEXTO = set(DTYPES)
HORAS = ["CRSDepTime", "DepTime", "WheelsOff", "WheelsOn", "CRSArrTime", "ArrTime", "FirstDepTime"]
ENTEROS = {
    "Year", "Quarter", "Month", "DayofMonth", "DayOfWeek", "DOT_ID_Reporting_Airline",
    "Flight_Number_Reporting_Airline", "OriginAirportID", "DestAirportID",
}
CAUSAS = ["CarrierDelay", "WeatherDelay", "NASDelay", "SecurityDelay", "LateAircraftDelay"]


def tipo_arrow(col):
    if col == "FlightDate":
        return pa.timestamp("ns")
    if col in TEXTO:
        return pa.string()
    return pa.int64() if col in ENTEROS else pa.float64()


ESQUEMA = pa.schema([(c, tipo_arrow(c)) for c in COLUMNAS_SELECCIONADAS])


def normalizar(df):
    """Convierte tipos y recupera los nulos que la copia guardó como 0."""
    df = df.copy()
    for c in df.columns:
        if c == "FlightDate":
            df[c] = pd.to_datetime(df[c], format="%Y-%m-%d")
        elif c in TEXTO:
            s = df[c].str.strip()
            df[c] = s.mask(s == "").astype("string")
        else:
            df[c] = pd.to_numeric(df[c], errors="raise")

    sin_salida = pd.to_numeric(df["DepTime"]).fillna(0).eq(0)
    sin_regreso = pd.to_numeric(df["FirstDepTime"]).fillna(0).eq(0)
    sin_llegada = df["Cancelled"].eq(1) | df["Diverted"].eq(1)
    no_desviado = df["Diverted"].ne(1)
    llego_tras_desvio = df["DivReachedDest"].eq(1)
    reglas = [
        (sin_salida, ["DepTime", "DepDelay", "DepDelayMinutes", "DepDel15"]),
        (df["WheelsOff"].isna(), ["TaxiOut"]),
        (df["WheelsOn"].isna(), ["TaxiIn", "ArrTime"]),
        (sin_llegada, ["ArrDelay", "ArrDelayMinutes", "ArrDel15", "ActualElapsedTime", "AirTime"]),
        (sin_llegada | df["ArrDel15"].ne(1), CAUSAS),
        (sin_regreso, ["FirstDepTime", "TotalAddGTime", "LongestAddGTime"]),
        (~llego_tras_desvio, ["DivArrDelay"]),
        (no_desviado | llego_tras_desvio, ["DivDistance"]),
        (no_desviado, ["DivReachedDest"]),
    ]
    for mascara, columnas in reglas:
        df.loc[mascara, columnas] = pd.NA

    for c in HORAS:
        df[c] = df[c].str.zfill(4)
    return df


def registrar(fila):
    nuevo = not MANIFIESTO.exists()
    with open(MANIFIESTO, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(fila))
        if nuevo:
            w.writeheader()
        w.writerow(fila)


def procesar_anio(anio, meses):
    salidas = {m: bts.DIR_PARQUET / f"On_Time_{anio}_{m:02d}.parquet" for m in meses}
    pendientes = {m: r for m, r in salidas.items() if not r.exists()}
    if not pendientes:
        print(f"✓ {anio}: todos los meses pedidos ya existen")
        return

    crudo = DIR_CRUDO / f"ontime_{anio}.csv.gz"
    if not crudo.exists():
        print(f"↓ {anio} descargando…")
        bts.descargar(URL.format(anio=anio), crudo)

    temporales = {m: r.with_suffix(".part") for m, r in pendientes.items()}
    escritores, filas = {}, dict.fromkeys(pendientes, 0)
    try:
        lector = pd.read_csv(
            crudo, usecols=COLUMNAS_SELECCIONADAS, dtype=str, keep_default_na=False, chunksize=250_000
        )
        for bloque in lector:
            for mes, parte in bloque.groupby(bloque["Month"].astype(int)):
                if mes not in pendientes:
                    continue
                tabla = pa.Table.from_pandas(
                    normalizar(parte[COLUMNAS_SELECCIONADAS]), schema=ESQUEMA, preserve_index=False
                )
                if mes not in escritores:
                    escritores[mes] = pq.ParquetWriter(temporales[mes], ESQUEMA)
                escritores[mes].write_table(tabla)
                filas[mes] += len(parte)
    finally:
        for w in escritores.values():
            w.close()

    # Solo se publica si el archivo se leyó hasta el final.
    huella = bts.sha256(crudo)
    for mes in sorted(pendientes):
        if not filas[mes]:
            print(f"✗ {anio}-{mes:02d}: la copia no tiene datos de este mes")
            continue
        temporales[mes].replace(pendientes[mes])
        registrar({
            "anio": anio,
            "mes": mes,
            "fuente": "copia ClickHouse (2022-05-29) de BTS",
            "url": URL.format(anio=anio),
            "fecha_importacion_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "bytes_crudo": crudo.stat().st_size,
            "sha256_crudo": huella,
            "filas": filas[mes],
            "columnas": len(ESQUEMA),
            "archivo_parquet": pendientes[mes].relative_to(bts.RAIZ).as_posix(),
        })
        print(f"✓ {anio}-{mes:02d}: {filas[mes]:,} filas, {len(ESQUEMA)} columnas")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--inicio", type=int, default=2012)
    p.add_argument("--fin", type=int, default=2022)
    p.add_argument("--meses", type=int, nargs="+", default=list(range(1, 13)))
    args = p.parse_args()
    DIR_CRUDO.mkdir(parents=True, exist_ok=True)
    bts.DIR_PARQUET.mkdir(parents=True, exist_ok=True)
    for anio in range(args.inicio, args.fin + 1):
        procesar_anio(anio, args.meses)


if __name__ == "__main__":
    main()
