"""02 · Limpieza y variables derivadas (Fase 3).

Lee   data/interim/bts_mensual/On_Time_YYYY_MM.parquet
Crea  data/processed/flights_clean_<versión>/On_Time_YYYY_MM.parquet
      reports/validacion_limpieza.csv  (conteos antes/después y pruebas de calidad por mes)

Se detiene con error si un mes no pasa las pruebas críticas.
Uso: .venv/bin/python etl/02_limpiar_vuelos.py
"""

import holidays
import numpy as np
import pandas as pd

from comun import AEROPUERTOS, LIMPIO, MENSUAL, REPORTES, meses_disponibles

CLAVE = ["FlightDate", "Reporting_Airline", "Flight_Number_Reporting_Airline", "Origin", "CRSDepTime"]


def minutos(hhmm):
    """'0730' -> 450. BTS usa 2400 para la medianoche."""
    n = pd.to_numeric(hhmm)
    return (n // 100) * 60 + n % 100


def a_utc(fecha, hhmm, codigo):
    """Hora local programada -> UTC, según la zona horaria del aeropuerto."""
    local = fecha + pd.to_timedelta(minutos(hhmm), unit="m")
    zona = codigo.map(lambda c: AEROPUERTOS[c]["tz"])
    salida = pd.Series(pd.NaT, index=local.index, dtype="datetime64[ns, UTC]")
    for tz, idx in zona.groupby(zona).groups.items():
        # Horas que se repiten o no existen por el cambio de horario.
        s = local.loc[idx].dt.tz_localize(tz, ambiguous=True, nonexistent="shift_forward")
        salida.loc[idx] = s.dt.tz_convert("UTC")
    return salida


def limpiar(df):
    antes = len(df)
    df = df.drop_duplicates()
    duplicados = antes - len(df)
    df = df.sort_values(CLAVE, kind="stable").reset_index(drop=True)
    fecha = df["FlightDate"]

    # Identificador determinista: AAAAMM + número de orden dentro del mes.
    df["flight_id"] = (fecha.dt.year * 100 + fecha.dt.month) * 1_000_000 + np.arange(1, len(df) + 1)
    df["fecha_id"] = fecha.dt.strftime("%Y%m%d").astype(int)
    df["semana"] = fecha.dt.isocalendar().week.astype(int)
    df["trimestre"] = fecha.dt.quarter

    festivos = holidays.US(years=range(fecha.dt.year.min(), fecha.dt.year.max() + 1))
    df["es_festivo"] = fecha.dt.date.map(lambda d: d in festivos)

    df["hora_salida"] = (minutos(df["CRSDepTime"]) // 60 % 24).astype(int)
    df["franja_horaria"] = pd.cut(
        df["hora_salida"], [-1, 5, 11, 17, 23], labels=["Madrugada", "Mañana", "Tarde", "Noche"]
    ).astype(str)

    df["estado_vuelo"] = np.select(
        [df["Cancelled"].eq(1), df["Diverted"].eq(1)], ["Cancelado", "Desviado"], "Completado"
    )
    # Minutos de llegada tarde (adelantos = 0). No se suma el retraso de salida porque se contaría dos veces.
    df["retraso_total"] = df["ArrDelay"].clip(lower=0)
    df["categoria_retraso"] = np.select(
        [df["estado_vuelo"].ne("Completado"), df["ArrDelay"].lt(15), df["ArrDelay"].lt(45), df["ArrDelay"].lt(120)],
        ["Sin llegada regular", "A tiempo", "Leve (15-44)", "Moderado (45-119)"], "Severo (120+)",
    )

    df["salida_prog_utc"] = a_utc(fecha, df["CRSDepTime"], df["Origin"])
    df["llegada_prog_utc"] = df["salida_prog_utc"] + pd.to_timedelta(df["CRSElapsedTime"], unit="m")
    df["salida_real_utc"] = df["salida_prog_utc"] + pd.to_timedelta(df["DepDelay"], unit="m")
    df["llegada_real_utc"] = df["llegada_prog_utc"] + pd.to_timedelta(df["ArrDelay"], unit="m")
    return df, duplicados


def coincide_hora_llegada(df):
    """Control independiente del UTC: la llegada calculada debe dar la hora local publicada."""
    zona = df["Dest"].map(lambda c: AEROPUERTOS[c]["tz"])
    ok = pd.Series(False, index=df.index)
    for tz, idx in zona.groupby(zona).groups.items():
        loc = df.loc[idx, "llegada_prog_utc"].dt.tz_convert(tz)
        ok.loc[idx] = (loc.dt.hour * 60 + loc.dt.minute) == minutos(df.loc[idx, "CRSArrTime"]) % 1440
    return ok.mean()


def main():
    LIMPIO.mkdir(parents=True, exist_ok=True)
    REPORTES.mkdir(exist_ok=True)
    filas = []
    for ruta in meses_disponibles(MENSUAL):
        crudo = pd.read_parquet(ruta)
        n = len(crudo)
        df, dup = limpiar(crudo)
        comp = df["estado_vuelo"].eq("Completado")
        tarde = df[comp & df["ArrDel15"].eq(1)]
        causas = tarde[["CarrierDelay", "WeatherDelay", "NASDelay", "SecurityDelay", "LateAircraftDelay"]].sum(axis=1)
        r = {
            "mes": ruta.stem[-7:].replace("_", "-"), "filas_crudas": n, "duplicados": dup, "filas_limpias": len(df),
            "clave_repetida": int(df.duplicated(CLAVE).sum()),
            "cancelados": int(df["Cancelled"].sum()), "desviados": int(df["Diverted"].sum()),
            "completados_sin_retraso_llegada": int(df.loc[comp, "ArrDelay"].isna().sum()),
            "etiqueta_ArrDel15_incoherente": int((df.loc[comp, "ArrDelay"].ge(15) != df.loc[comp, "ArrDel15"].eq(1)).sum()),
            "causas_no_cuadran": int((causas != tarde["ArrDelay"]).sum()),
            "distancia_invalida": int(df["Distance"].le(0).sum()),
            "duracion_prog_invalida": int((~df["CRSElapsedTime"].gt(0)).sum()),
            "sin_matricula": int(df["Tail_Number"].isna().sum()),
            "pct_hora_llegada_coincide_utc": round(coincide_hora_llegada(df) * 100, 3),
        }
        filas.append(r)
        criticas = ["completados_sin_retraso_llegada", "etiqueta_ArrDel15_incoherente", "distancia_invalida"]
        if any(r[c] for c in criticas) or len(df) + dup != n or not df["flight_id"].is_unique:
            raise SystemExit(f"✗ {r['mes']} no pasa las pruebas críticas: {r}")
        tmp = (LIMPIO / ruta.name).with_suffix(".part")
        df.to_parquet(tmp, index=False)
        tmp.replace(LIMPIO / ruta.name)
        print(f"✓ {r['mes']}: {len(df):,} filas")
    rep = pd.DataFrame(filas)
    rep.to_csv(REPORTES / "validacion_limpieza.csv", index=False)
    print(rep.T.to_string())


if __name__ == "__main__":
    main()
