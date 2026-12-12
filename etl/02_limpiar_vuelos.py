"""02 · Limpieza y columnas derivadas (Fase 3 · Data Preparation).

Lee los parquet mensuales de `data/interim/bts_mensual/` y produce:
  1. `data/processed/flights_clean_v1.0/anio=YYYY.parquet` — vuelos limpios + columnas derivadas.
  2. `data/processed/stats_limpieza.csv` — métricas por año, insumo del informe de calidad (DA).
  3. `data/interim/dim_fecha.csv` — calendario con es_festivo, insumo de la Fase 4.

Reglas de negocio codificadas (borrador del modelo del Data Analyst):
  R1  retraso_total = minutos de retraso de llegada; adelantos = 0.
  R2  categoria_retraso: <15 | 15-29 | 30-59 | 60-119 | 120+ min.
  R3  franja_salida sobre la hora PROGRAMADA (CRSDepTime): 00-05 | 06-11 | 12-17 | 18-23.
  R4  puntualidad BTS: cancelados y desviados cuentan como NO puntuales.
  R5  "Aerolíneas que reportan todo 2012-2022" no se materializa como columna:
      el modelo oficial la resuelve por consulta (COUNT DISTINCT de años por aerolínea).
  R6  periodo_festivo: ventana de ±3 días alrededor de Acción de Gracias, Navidad
      y 4 de julio (misma definición que el EDA, PN-04); "Día normal" en el resto.

Reglas de limpieza (checklist docs/00_gobierno_datos.md §6):
  - duplicados por clave del vuelo (FlightDate + Reporting_Airline + Flight_Number + Origin)
  - nulos, rangos y outliers CONTADOS y documentados; los outliers se marcan, no se borran
  - los datos crudos nunca se tocan: esta etapa solo escribe en interim/ y processed/

Uso (desde la raíz del repo):
    python etl/02_limpiar_vuelos.py                  # procesa todo lo que exista descargado
    python etl/02_limpiar_vuelos.py --anio 2012     # prueba con un año
"""

import argparse
import datetime as dt
import gc
import sys
from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parent.parent
DIR_ENTRADA = RAIZ / "data" / "interim" / "bts_mensual"
DIR_SALIDA = RAIZ / "data" / "processed" / "flights_clean_v1.0"
STATS = RAIZ / "data" / "processed" / "stats_limpieza.csv"
DIM_FECHA_CSV = RAIZ / "data" / "interim" / "dim_fecha.csv"

CLAVE_VUELO = ["FlightDate", "Reporting_Airline", "Flight_Number_Reporting_Airline", "Origin"]

ETIQUETAS_FRANJA = ["00-05", "06-11", "12-17", "18-23"]
ETIQUETAS_CATEGORIA = ["<15", "15-29", "30-59", "60-119", "120+"]
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
         "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
UMBRALES_OUTLIER = 600  # min (10 h): se marca, no se elimina

COLUMNAS_NULOS = [
    "ArrDelayMinutes", "DepDelayMinutes", "Distance", "CRSDepTime",
    "CarrierDelay", "WeatherDelay", "NASDelay", "SecurityDelay", "LateAircraftDelay",
]

# Sin estas columnas el análisis del grupo es imposible (ver etl/01b: la descarga
# rápida de la web de BTS NO incluye las de llegada)
REQUERIDAS = [
    "FlightDate", "Reporting_Airline", "Flight_Number_Reporting_Airline", "Origin",
    "OriginAirportID", "DestAirportID", "CRSDepTime", "DepDelayMinutes",
    "ArrDelayMinutes", "ArrDel15", "Cancelled", "Diverted", "Distance",
]


def franja_salida_de_hora(serie_hhmm):
    """R3: franja 00-05/06-11/12-17/18-23 a partir de la hora hhmm programada (string).

    La hora 2400 (fin del día en BTS) se trata como medianoche (franja 00-05).
    """
    t = pd.to_numeric(serie_hhmm, errors="coerce")  # ej. '631' -> 631
    hora = (t // 100).astype("Float64")
    hora = hora.where(hora != 24, 0)  # 2400 -> 00
    idx = (hora // 6).astype("Int64")
    return pd.array(
        [ETIQUETAS_FRANJA[i] if pd.notna(i) and 0 <= i < 4 else None for i in idx],
        dtype="object",
    )


def limpiar_mes(df):
    """Aplica todas las reglas de limpieza y derivación a un mes de datos."""
    faltan = [c for c in REQUERIDAS if c not in df.columns]
    if faltan:
        sys.exit(
            "\n✗ El parquet no trae columnas indispensables: " + ", ".join(faltan) +
            "\n  La descarga rápida de la web de BTS no incluye las columnas de llegada."
            "\n  Usa etl/01_descargar_bts.py (PREZIP trae las ~110 columnas) o marca los"
            "\n  campos de llegada en el Data Browser antes de descargar (etl/01b los importa)."
        )
    filas_antes = len(df)

    # --- estado del vuelo (R4 usa Cancelled/Diverted tal cual) ---
    # (todas las derivadas se calculan ANTES de quitar duplicados: así pandas
    #  no emite SettingWithCopyWarning y los conteos quedan sobre el final)
    df = df.copy()
    df["Cancelled"] = pd.to_numeric(df["Cancelled"], errors="coerce").fillna(0)
    df["Diverted"] = pd.to_numeric(df["Diverted"], errors="coerce").fillna(0)
    df["estado_vuelo"] = np.select(
        [df["Cancelled"] == 1, df["Diverted"] == 1],
        ["cancelado", "desviado"],
        default="operado",
    )

    # --- R1: retraso_total (minutos de retraso de llegada, adelantos = 0) ---
    df["retraso_total"] = pd.to_numeric(df["ArrDelayMinutes"], errors="coerce").clip(lower=0)

    # --- R2: categoria de retraso (solo vuelos operados llegan con valor) ---
    df["categoria_retraso"] = pd.cut(
        df["retraso_total"],
        bins=[0, 15, 30, 60, 120, np.inf],
        labels=ETIQUETAS_CATEGORIA,
        right=False,
    ).astype("object")  # NaN en cancelados/desviados

    # --- R3: franja de la salida programada ---
    df["franja_salida"] = franja_salida_de_hora(df["CRSDepTime"])

    # --- R4: puntualidad BTS (cancelados y desviados = NO puntuales) ---
    arr_del15 = pd.to_numeric(df["ArrDel15"], errors="coerce").fillna(-1)
    df["puntual"] = (
        (df["estado_vuelo"] == "operado") & (arr_del15 == 0)
    ).astype("int8")

    # --- outliers marcados, no eliminados ---
    df["outlier_retraso"] = (df["retraso_total"] > UMBRALES_OUTLIER).astype("int8")

    # --- duplicados por clave natural del vuelo (al final: la clave no usa
    #     columnas derivadas y los conteos de calidad quedan sobre lo final) ---
    duplicados = df.duplicated(subset=CLAVE_VUELO, keep="first").sum()
    df = df.drop_duplicates(subset=CLAVE_VUELO, keep="first")

    # --- calidad: conteos para el informe del DA ---
    calidad = {
        "filas_leidas": filas_antes,
        "duplicados_eliminados": int(duplicados),
        "vuelos_operados": int((df["estado_vuelo"] == "operado").sum()),
        "vuelos_cancelados": int((df["estado_vuelo"] == "cancelado").sum()),
        "vuelos_desviados": int((df["estado_vuelo"] == "desviado").sum()),
        "vuelos_puntuales": int(df["puntual"].sum()),
        "outliers_retraso": int(df["outlier_retraso"].sum()),
        "distancia_invalida": int((pd.to_numeric(df["Distance"], errors="coerce") <= 0).sum()),
    }
    return df, calidad


def _festivos_principales(anio):
    """Fechas de los 3 festivos del EDA (PN-04): 4.º jueves de noviembre,
    Navidad y 4 de julio. Devuelve dict fecha -> nombre del festivo."""
    nov1 = dt.date(anio, 11, 1)
    accion_gracias = nov1 + dt.timedelta(days=(3 - nov1.weekday()) % 7 + 21)
    return {
        "Accion de Gracias": accion_gracias,
        "Navidad": dt.date(anio, 12, 25),
        "4 de julio": dt.date(anio, 7, 4),
    }


def periodo_festivo_de_fecha(fecha):
    """Ventana de ±3 días alrededor de los 3 festivos principales (igual que el
    EDA, PN-04): 'Accion de Gracias', 'Navidad', '4 de julio' o 'Día normal'.

    Si dos ventanas se solapan (no ocurre con estos festivos), gana la primera
    del orden Navidad > 4 de julio > Acción de Gracias, como en el notebook.
    """
    for nombre in ("Navidad", "4 de julio", "Accion de Gracias"):
        delta = abs(fecha - _festivos_principales(fecha.year)[nombre]).days
        if delta <= 3:
            return nombre
    return "Día normal"


def generar_dim_fecha():
    """Calendario 2012-2022 con festivos federales de EE. UU. (para dim_fecha, Fase 4)."""
    try:
        import holidays as lib_holidays
        festivos = lib_holidays.US(years=range(2012, 2023))
    except ImportError:
        print("⚠ librería 'holidays' no instalada: es_festivo quedará en False "
              "(pip install holidays y re-ejecutar)")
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
    dias = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
    dim["nombre_dia"] = dim["dia_semana"].map(dict(enumerate(dias, start=1)))
    dim["es_fin_semana"] = dim["dia_semana"].isin([6, 7])
    dim["es_festivo"] = dim["fecha"].dt.date.isin(set(festivos))
    dim["nombre_festivo"] = [
        festivos.get(d, "") for d in dim["fecha"].dt.date
    ]
    # Ventana ±3 días de los 3 festivos principales (PN-04); alimenta
    # dim_fecha.periodo_festivo y el panel de festivos del dashboard.
    dim["periodo_festivo"] = [periodo_festivo_de_fecha(d) for d in dim["fecha"].dt.date]
    dim = dim.drop(columns=["fecha"])
    dim.to_csv(DIM_FECHA_CSV, index=False)
    print(f"✓ dim_fecha escrita: {len(dim)} días ({DIM_FECHA_CSV})")


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--anio", type=int, default=None, help="procesa un solo año")
    args = p.parse_args()

    archivos = sorted(DIR_ENTRADA.glob("On_Time_*.parquet"))
    if not archivos:
        sys.exit(f"No hay parquet en {DIR_ENTRADA}. Ejecuta primero etl/01_descargar_bts.py")
    if args.anio:
        archivos = [a for a in archivos if f"_{args.anio}_" in a.name]

    por_anio = {}
    for a in archivos:
        # On_Time_YYYY_MM.parquet -> el año es la 3.ª parte
        anio = int(a.stem.split("_")[2])
        por_anio.setdefault(anio, []).append(a)

    DIR_SALIDA.mkdir(parents=True, exist_ok=True)
    stats = []
    for anio in sorted(por_anio):
        partes = []
        acumulado = {k: 0 for k in
                     ["filas_leidas", "duplicados_eliminados", "vuelos_operados",
                      "vuelos_cancelados", "vuelos_desviados", "vuelos_puntuales",
                      "outliers_retraso", "distancia_invalida"]}
        nulos_suma, nulos_filas = {}, 0
        for a in por_anio[anio]:
            df = pd.read_parquet(a)
            df, calidad = limpiar_mes(df)
            for k in acumulado:
                acumulado[k] += calidad[k]
            if not nulos_suma:
                nulos_suma = {c: int(df[c].isna().sum()) for c in COLUMNAS_NULOS}
                nulos_filas = len(df)
            else:
                for c in COLUMNAS_NULOS:
                    nulos_suma[c] += int(df[c].isna().sum())
                nulos_filas += len(df)
            partes.append(df)
        limpio = pd.concat(partes, ignore_index=True)
        del partes
        destino = DIR_SALIDA / f"anio={anio}.parquet"
        limpio.to_parquet(destino, index=False)
        print(f"✓ {anio}: {len(limpio):,} filas limpias -> {destino}")
        del limpio
        gc.collect()

        fila = {"anio": anio, **acumulado}
        for c in COLUMNAS_NULOS:
            fila[f"pct_nulos_{c}"] = round(100 * nulos_suma[c] / nulos_filas, 3)
        stats.append(fila)

    pd.DataFrame(stats).to_csv(STATS, index=False)
    print(f"\n✓ Estadísticas de calidad: {STATS} (pásalas al Data Administrator)")
    print("\nChangelog (docs/03_data_preparation/changelog_datos.md) — fila a agregar:")
    print("  | 1.0 | hoy | DE | Limpieza inicial + columnas derivadas R1-R4 | "
         f"{sum(s['filas_leidas'] - s['duplicados_eliminados'] for s in stats):,} filas | "
         "etl/02_limpiar_vuelos.py |")
    generar_dim_fecha()


if __name__ == "__main__":
    main()
