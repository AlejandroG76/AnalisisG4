"""01 · Descarga de BTS On-Time Performance (Grupo 4: 2012–2022).

Para cada mes:
  1. Descarga el ZIP pre-empaquetado de BTS a data/raw/zip/ (dato crudo, nunca se modifica).
  2. Extrae solo las columnas seleccionadas (etl/columnas.py) y las guarda en
     data/interim/bts_mensual/On_Time_YYYY_MM.parquet.
  3. Registra procedencia en data/raw/manifiesto_descargas.csv
     (url, fecha de descarga, tamaño, sha256, filas, columnas) -> insumo del inventario de fuentes.

Es reanudable: si el parquet de un mes ya existe, lo salta.

Uso (desde la raíz del repo):
    python etl/01_descargar_bts.py                       # 2012-01 a 2022-12
    python etl/01_descargar_bts.py --inicio 2012 --fin 2012 --meses 1   # prueba con un mes
    python etl/01_descargar_bts.py --borrar-zip          # ahorra disco (~3-4 GB de ZIPs)
"""

import argparse
import csv
import hashlib
import sys
import time
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from columnas import COLUMNAS_SELECCIONADAS, DTYPES  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
DIR_ZIP = RAIZ / "data" / "raw" / "zip"
DIR_PARQUET = RAIZ / "data" / "interim" / "bts_mensual"
MANIFIESTO = RAIZ / "data" / "raw" / "manifiesto_descargas.csv"

URL_BTS = (
    "https://transtats.bts.gov/PREZIP/"
    "On_Time_Reporting_Carrier_On_Time_Performance_1987_present_{anio}_{mes}.zip"
)
CAMPOS_MANIFIESTO = [
    "anio", "mes", "url", "fecha_descarga_utc", "bytes_zip", "sha256_zip",
    "filas", "columnas", "archivo_parquet",
]


def descargar(url, destino, intentos=4):
    """Descarga con reintentos y espera exponencial. Escribe a .part y renombra al final."""
    temporal = destino.with_suffix(".part")
    peticion = urllib.request.Request(url, headers={"User-Agent": "crisp-dm-student-project/1.0"})
    for intento in range(1, intentos + 1):
        try:
            with urllib.request.urlopen(peticion, timeout=120) as resp, open(temporal, "wb") as f:
                while True:
                    bloque = resp.read(1 << 20)
                    if not bloque:
                        break
                    f.write(bloque)
            temporal.rename(destino)
            return
        except Exception as e:  # noqa: BLE001
            espera = 5 * 2 ** (intento - 1)
            print(f"   ⚠ intento {intento}/{intentos} falló ({e}); reintento en {espera}s")
            time.sleep(espera)
    raise RuntimeError(f"No se pudo descargar {url}")


def sha256(ruta):
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def leer_columnas(ruta_zip):
    """Lee el primer CSV del ZIP quedándose solo con las columnas seleccionadas."""
    with zipfile.ZipFile(ruta_zip) as z:
        nombre_csv = next(n for n in z.namelist() if n.lower().endswith(".csv"))
        with z.open(nombre_csv) as f:
            encabezado = pd.read_csv(f, nrows=0).columns
        faltantes = [c for c in COLUMNAS_SELECCIONADAS if c not in encabezado]
        if faltantes:
            # Posible cambio de esquema: se reporta (va al informe de calidad) y se sigue.
            print(f"   ⚠ columnas ausentes en {nombre_csv}: {faltantes}")
        usar = [c for c in COLUMNAS_SELECCIONADAS if c in encabezado]
        with z.open(nombre_csv) as f:
            return pd.read_csv(
                f,
                usecols=usar,
                dtype={k: v for k, v in DTYPES.items() if k in usar},
                parse_dates=["FlightDate"],
                low_memory=False,
            )


def registrar(fila):
    nuevo = not MANIFIESTO.exists()
    with open(MANIFIESTO, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CAMPOS_MANIFIESTO)
        if nuevo:
            w.writeheader()
        w.writerow(fila)


def procesar_mes(anio, mes, borrar_zip):
    salida = DIR_PARQUET / f"On_Time_{anio}_{mes:02d}.parquet"
    if salida.exists():
        print(f"✓ {anio}-{mes:02d} ya existe, se salta")
        return
    url = URL_BTS.format(anio=anio, mes=mes)
    ruta_zip = DIR_ZIP / f"On_Time_{anio}_{mes:02d}.zip"
    if not ruta_zip.exists():
        print(f"↓ {anio}-{mes:02d} descargando…")
        descargar(url, ruta_zip)
    df = leer_columnas(ruta_zip)
    df.to_parquet(salida, index=False)
    registrar({
        "anio": anio,
        "mes": mes,
        "url": url,
        "fecha_descarga_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "bytes_zip": ruta_zip.stat().st_size,
        "sha256_zip": sha256(ruta_zip),
        "filas": len(df),
        "columnas": df.shape[1],
        "archivo_parquet": salida.relative_to(RAIZ).as_posix(),
    })
    print(f"✓ {anio}-{mes:02d}: {len(df):,} filas, {df.shape[1]} columnas")
    if borrar_zip:
        ruta_zip.unlink()


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--inicio", type=int, default=2012)
    p.add_argument("--fin", type=int, default=2022)
    p.add_argument("--meses", type=int, nargs="+", default=list(range(1, 13)))
    p.add_argument("--borrar-zip", action="store_true", help="borra el ZIP tras extraer")
    args = p.parse_args()

    DIR_ZIP.mkdir(parents=True, exist_ok=True)
    DIR_PARQUET.mkdir(parents=True, exist_ok=True)

    errores = []
    for anio in range(args.inicio, args.fin + 1):
        for mes in args.meses:
            try:
                procesar_mes(anio, mes, args.borrar_zip)
            except Exception as e:  # noqa: BLE001
                print(f"✗ {anio}-{mes:02d}: {e}")
                errores.append(f"{anio}-{mes:02d}")
    if errores:
        print(f"\nMeses con error ({len(errores)}): {', '.join(errores)} — vuelve a ejecutar para reintentar.")
        sys.exit(1)
    print("\nListo. Revisa data/raw/manifiesto_descargas.csv")


if __name__ == "__main__":
    main()
