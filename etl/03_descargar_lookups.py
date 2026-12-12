"""03 · Descarga de las lookup tables que enriquecen el modelo estrella oficial
(04_modelo_estrella del grupo · Fase 3 · RA-04).

Baja a `data/external/`:
  - L_UNIQUE_CARRIERS : código de aerolínea -> nombre oficial (dim_airline)
  - L_CANCELLATION    : código A/B/C/D -> motivo de cancelación (dim_cancelacion)
  - L_Airport_ID      : airport_id BTS -> "Ciudad, ST: Nombre aeropuerto" (dim_airport)
  - aeropuertos_lookup.csv : lat/long/zona_horaria de aeropuertos EE. UU. (OpenFlights),
    insumo para convertir horas locales a UTC (fact_flights) y para el mapa (RA-08).

Importante: BTS migró su Data Browser. Los enlaces "Get Lookup Table" ya NO usan
`?Lookup=NOMBRE` (ese formato ahora responde con la portada HTML); usan un parámetro
ofuscado `Y11x72=<ROT13 del nombre interno>` (p. ej. L_unIquE_CArrIErs →
Y_haVdhR_PNeeVRef, L_Airport_ID → Y_Nvecbeg_VQ). Este script usa la URL nueva como
primaria y la vieja como respaldo, y además:
  1. se presenta con headers de navegador,
  2. valida el contenido antes de guardarlo (un HTML NO se guarda como .csv),
  3. detecta y re-descarga archivos .csv previamente guardados como HTML,
  4. nunca deja un archivo inválido en data/external/.

aeropuertos_lookup.csv se construye desde OpenFlights (dominio público) filtrando
EE. UU. + territorios; si la descarga falla, se conserva la copia empaquetada.

Si BTS no entrega un CSV, la carga (etl/04) funciona igual con nombres de respaldo;
estas tablas solo mejoran las etiquetas del dashboard y la conversión a UTC.

Uso (desde la raíz del repo):
    python etl/03_descargar_lookups.py             # descarga lo que falte o esté roto
    python etl/03_descargar_lookups.py --forzar    # re-descarga aunque existan
"""

import argparse
import csv
import io
import time
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DIR = RAIZ / "data" / "external"

# Primarias: URL nueva del Data Browser (param_ofuscado = ROT13 del nombre interno).
# Respaldos: formato viejo ?Lookup=NOMBRE, por si BTS vuelve a comportarse distinto.
LOOKUPS = {
    "L_UNIQUE_CARRIERS": [
        "https://www.transtats.bts.gov/Download_Lookup.asp?Y11x72=Y_haVdhR_PNeeVRef",
        "https://www.transtats.bts.gov/Download_Lookup.asp?Lookup=L_UNIQUE_CARRIERS",
    ],
    "L_CANCELLATION": [
        "https://www.transtats.bts.gov/Download_Lookup.asp?Y11x72=Y_PNaPRYYNgVba",
        "https://www.transtats.bts.gov/Download_Lookup.asp?Lookup=L_CANCELLATION",
    ],
    # airport_id BTS -> "Ciudad, ST: Nombre" (dim_airport.nombre_aeropuerto)
    "L_Airport_ID": [
        "https://www.transtats.bts.gov/Download_Lookup.asp?Y11x72=Y_Nvecbeg_VQ",
        "https://www.transtats.bts.gov/Download_Lookup.asp?Lookup=L_Airport_ID",
    ],
}

# OpenFlights (dominio público): nombres + coordenadas + zona horaria de aeropuertos.
URL_OPENFLIGHTS = "https://raw.githubusercontent.com/jpatokal/openflights/master/data/airports.dat"
PAISES_US = {"United States", "Puerto Rico", "Guam", "U.S. Virgin Islands",
             "Virgin Islands", "Northern Mariana Islands", "American Samoa"}

# BTS devuelve la portada HTML a los requests que no parecen de navegador.
HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                   "AppleWebKit/537.36 (KHTML, like Gecko) "
                   "Chrome/124.0.0.0 Safari/537.36"),
    "Accept": "text/csv,application/csv,text/html;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9,es;q=0.8",
    "Referer": "https://www.transtats.bts.gov/DL_SelectFields.asp",
}


def es_html(contenido: bytes) -> bool:
    """True si el contenido es la portada HTML de BTS en lugar del CSV."""
    inicio = contenido[:2048].lstrip(b"\xef\xbb\xbf \t\r\n")
    if inicio[:1] == b"<":
        return True
    plano = inicio[:400].lower()
    return b"<html" in plano or b"<!doctype" in plano


def es_csv_valido(contenido: bytes) -> bool:
    """CSV no vacío: al menos una línea con contenido y sin marcado HTML."""
    return bool(contenido.strip()) and not es_html(contenido)


def archivo_valido(ruta: Path) -> bool:
    try:
        return es_csv_valido(ruta.read_bytes())
    except OSError:
        return False


def descargar(nombre, urls, destino, intentos=4):
    """Prueba cada URL (nueva primero, vieja de respaldo) hasta lograr un CSV válido.
    Devuelve (ok, motivo_del_fallo). Nunca deja un archivo inválido en disco."""
    razon = "sin intentar"
    intento = 0
    while intento < intentos:
        url = urls[intento % len(urls)]
        intento += 1
        try:
            peticion = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(peticion, timeout=60) as resp:
                contenido = resp.read()
            if es_csv_valido(contenido):
                destino.write_bytes(contenido)
                return True, None
            razon = "BTS respondió 200 pero entregó HTML (portada), no el CSV"
        except Exception as e:  # noqa: BLE001
            razon = f"{type(e).__name__}: {e}"
        print(f"   ⚠ {nombre}: intento {intento}/{intentos} falló → {razon}")
        if intento < intentos:
            time.sleep(5)
    if destino.exists():
        destino.unlink()
    return False, razon


def _escribir_aeropuertos(destino, lineas_pais):
    """Escribe aeropuertos_lookup.csv (iata,nombre,ciudad,pais,lat,lon,zona_horaria)."""
    filas = []
    for reg in csv.reader(io.StringIO(lineas_pais)):
        # columnas OpenFlights: 2 nombre, 3 ciudad, 4 país, 5 IATA, 7 lat, 8 lon,
        #                       12 tz-db ("America/…")
        if len(reg) < 12 or reg[3] not in PAISES_US:
            continue
        iata, tz = reg[4].strip(), reg[11].strip()
        if not iata or not tz.startswith(("America/", "Pacific/")):
            continue
        filas.append({"iata": iata, "nombre": reg[1], "ciudad": reg[2], "pais": reg[3],
                      "lat": reg[6], "lon": reg[7], "zona_horaria": tz})
    if not filas:
        return False, "ningún aeropuerto EE. UU. con zona horaria en la respuesta"
    filas.sort(key=lambda f: f["iata"])
    with open(destino, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["iata", "nombre", "ciudad", "pais", "lat",
                                          "lon", "zona_horaria"])
        w.writeheader()
        w.writerows(filas)
    return True, None


def descargar_aeropuertos(destino):
    """Baja airports.dat de OpenFlights y lo convierte al CSV de aeropuertos EE. UU."""
    try:
        peticion = urllib.request.Request(URL_OPENFLIGHTS, headers=HEADERS)
        with urllib.request.urlopen(peticion, timeout=60) as resp:
            contenido = resp.read()
        if es_html(contenido):
            return False, "OpenFlights devolvió HTML (¿bloqueo de red?)"
        return _escribir_aeropuertos(destino, contenido.decode("utf-8", errors="replace"))
    except Exception as e:  # noqa: BLE001
        return False, f"{type(e).__name__}: {e}"


def instrucciones_manuales(fallos):
    print("\nNo se pudieron descargar: " + ", ".join(fallos))
    print("Descarga manual (2 min, desde tu navegador):")
    print("  1. Abre en el navegador la URL del lookup, p. ej.:")
    print("     https://www.transtats.bts.gov/Download_Lookup.asp?Lookup=L_UNIQUE_CARRIERS")
    print("  2. Verás el CSV en pantalla (Code,Description).")
    print("  3. Guárdalo con el mismo nombre en data/external/ (igual para los demás).")
    print("O continúa sin ellos: etl/04 usa respaldos y el pipeline no se detiene.")


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--forzar", action="store_true",
                        help="re-descarga aunque exista un CSV válido")
    args = parser.parse_args()

    DIR.mkdir(parents=True, exist_ok=True)
    fallos = []
    for nombre, urls in LOOKUPS.items():
        destino = DIR / f"{nombre}.csv"
        if destino.exists() and not archivo_valido(destino):
            print(f"⚠ {nombre}: el .csv existente es HTML (descarga fallida anterior); se re-descarga")
        elif destino.exists() and archivo_valido(destino) and not args.forzar:
            print(f"✓ {nombre}: ya existe y es un CSV válido, se salta")
            continue
        ok, razon = descargar(nombre, urls, destino)
        if ok:
            print(f"✓ {nombre} → {destino}  ({destino.stat().st_size:,} bytes)")
        else:
            print(f"✗ {nombre}: descarga fallida ({razon})")
            fallos.append(nombre)

    # aeropuertos con coordenadas/zona horaria (OpenFlights)
    destino = DIR / "aeropuertos_lookup.csv"
    if destino.exists() and archivo_valido(destino) and not args.forzar:
        print("✓ aeropuertos_lookup.csv: ya existe y es válido, se salta")
    else:
        ok, razon = descargar_aeropuertos(destino)
        if ok:
            with open(destino, encoding="utf-8") as f:
                n = sum(1 for _ in f) - 1
            print(f"✓ aeropuertos_lookup.csv → {destino}  ({n:,} aeropuertos)")
        else:
            print(f"✗ aeropuertos_lookup.csv: descarga fallida ({razon})")
            if not destino.exists():
                fallos.append("aeropuertos_lookup.csv")
            else:
                print("   (se conserva la copia empaquetada; etl/04 la usa)")

    if fallos:
        instrucciones_manuales(fallos)


if __name__ == "__main__":
    main()
