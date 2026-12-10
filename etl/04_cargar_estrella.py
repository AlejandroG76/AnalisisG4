"""04 · Carga el modelo estrella en PostgreSQL con COPY y exporta los datos del dashboard.

Requiere la base levantada:  docker compose -f docker/docker-compose.yml up -d --wait
Recarga todo desde cero en una sola transacción: si algo falla, la base queda como estaba.
Uso: .venv/bin/python etl/04_cargar_estrella.py
"""

import io

import holidays
import pandas as pd
import psycopg2

from comun import AEROLINEAS, AEROPUERTOS, LIMPIO, RAIZ, REGION_POR_ESTADO, TABLERO, meses_disponibles

MESES = "Enero Febrero Marzo Abril Mayo Junio Julio Agosto Septiembre Octubre Noviembre Diciembre".split()
DIAS = "Lunes Martes Miércoles Jueves Viernes Sábado Domingo".split()
CANCELACION = {"-": "No cancelado", "A": "Aerolínea", "B": "Clima", "C": "Sistema aéreo (NAS)", "D": "Seguridad"}
ESTADOS = [("Completado", c) for c in ("A tiempo", "Leve (15-44)", "Moderado (45-119)", "Severo (120+)")] + [
    ("Cancelado", "Sin llegada regular"), ("Desviado", "Sin llegada regular")]

MEDIDAS = {
    "DepDelay": "retraso_salida", "ArrDelay": "retraso_llegada", "retraso_total": "retraso_total",
    "Distance": "distancia", "CRSElapsedTime": "duracion_prog", "ActualElapsedTime": "duracion_real",
    "TaxiOut": "taxi_salida", "TaxiIn": "taxi_llegada", "CarrierDelay": "retraso_aerolinea",
    "WeatherDelay": "retraso_clima", "NASDelay": "retraso_nas", "SecurityDelay": "retraso_seguridad",
    "LateAircraftDelay": "retraso_avion_previo",
}


def conectar():
    clave = dict(l.split("=", 1) for l in (RAIZ / "docker/.env").read_text().split())["DB_PASSWORD"]
    return psycopg2.connect(host="127.0.0.1", port=5433, dbname="vuelos", user="analisis", password=clave)


def copiar(cur, tabla, df):
    buf = io.StringIO()
    df.to_csv(buf, index=False, header=False)
    buf.seek(0)
    cur.copy_expert(f"COPY {tabla} ({', '.join(df.columns)}) FROM STDIN WITH (FORMAT csv, NULL '')", buf)


def dimensiones(rutas):
    aer, apt, fechas = {}, [], set()
    for r in rutas:
        d = pd.read_parquet(r, columns=["FlightDate", "Reporting_Airline", "DOT_ID_Reporting_Airline"] + [
            f"{p}{c}" for p in ("Origin", "Dest") for c in ("AirportID", "", "CityName", "State")])
        aer.update(dict.fromkeys(d["Reporting_Airline"].unique()))
        fechas |= set(d["FlightDate"].unique())
        for p in ("Origin", "Dest"):
            x = d[[f"{p}AirportID", p, f"{p}CityName", f"{p}State"]].drop_duplicates()
            x.columns = ["airport_id", "codigo_iata", "ciudad", "estado"]
            apt.append(x)
    codigos = sorted(aer)
    airline = pd.DataFrame({"airline_id": range(1, len(codigos) + 1), "codigo": codigos,
                            "nombre": [AEROLINEAS.get(c, c) for c in codigos]})
    a = pd.concat(apt).drop_duplicates("airport_id", keep="last").reset_index(drop=True)
    ref = lambda k: a["codigo_iata"].map(lambda c: AEROPUERTOS[c][k])  # noqa: E731
    a["nombre"], a["latitud"], a["longitud"], a["zona_horaria"] = ref("name"), ref("lat"), ref("lon"), ref("tz")
    a["region"] = a["estado"].map(REGION_POR_ESTADO).fillna("Territorios")
    f = pd.DataFrame({"fecha": pd.to_datetime(sorted(fechas))})
    fest = holidays.US(years=f.fecha.dt.year.unique().tolist())
    f["fecha_id"] = f.fecha.dt.strftime("%Y%m%d").astype(int)
    f["anio"], f["trimestre"], f["mes"], f["dia"] = f.fecha.dt.year, f.fecha.dt.quarter, f.fecha.dt.month, f.fecha.dt.day
    f["nombre_mes"] = f.mes.map(lambda m: MESES[m - 1])
    f["semana"] = f.fecha.dt.isocalendar().week.astype(int)
    f["dia_semana"] = f.fecha.dt.dayofweek + 1
    f["nombre_dia"] = f.dia_semana.map(lambda x: DIAS[x - 1])
    f["nombre_festivo"] = f.fecha.dt.date.map(fest.get)
    f["es_festivo"] = f["nombre_festivo"].notna()
    hora = pd.DataFrame({"hora_id": range(24), "franja": [["Madrugada", "Mañana", "Tarde", "Noche"][h // 6] for h in range(24)]})
    cancel = pd.DataFrame(CANCELACION.items(), columns=["cancelacion_id", "motivo"])
    estado = pd.DataFrame([(i, *e) for i, e in enumerate(ESTADOS, 1)], columns=["estado_id", "estado_vuelo", "categoria_retraso"])
    return {"dim_airline": airline, "dim_airport": a, "dim_fecha": f, "dim_hora": hora,
            "dim_cancelacion": cancel, "dim_estado": estado}


def main():
    rutas = meses_disponibles(LIMPIO)
    dims = dimensiones(rutas)
    id_aer = dims["dim_airline"].set_index("codigo").airline_id
    id_est = {e: i for i, e in enumerate(ESTADOS, 1)}
    with conectar() as con, con.cursor() as cur:
        cur.execute((RAIZ / "sql/ddl/01_modelo_estrella.sql").read_text())
        cur.execute("TRUNCATE dw.fact_flights, " + ", ".join(f"dw.{t}" for t in dims))
        for t, df in dims.items():
            copiar(cur, f"dw.{t}", df)
        for r in rutas:
            d = pd.read_parquet(r)
            fact = pd.DataFrame({
                "flight_id": d.flight_id, "airline_id": d.Reporting_Airline.map(id_aer),
                "origin_airport_id": d.OriginAirportID, "destination_airport_id": d.DestAirportID,
                "fecha_id": d.fecha_id, "hora_id": d.hora_salida,
                "cancelacion_id": d.CancellationCode.fillna("-"),
                "estado_id": [id_est[k] for k in zip(d.estado_vuelo, d.categoria_retraso)],
                "numero_vuelo": d.Flight_Number_Reporting_Airline, "matricula": d.Tail_Number,
                "estado_vuelo": d.estado_vuelo, "salida_prog_utc": d.salida_prog_utc,
                "llegada_prog_utc": d.llegada_prog_utc, "llegada_puntual": d.ArrDel15.eq(0),
                **{v: d[k].astype("Int64") for k, v in MEDIDAS.items()},
            })
            copiar(cur, "dw.fact_flights", fact)
            print(f"✓ {r.stem}: {len(fact):,} filas")
        cur.execute((RAIZ / "sql/dml/01_indices_y_vistas.sql").read_text())
        cur.execute((RAIZ / "sql/dml/02_validacion.sql").read_text())
        fallas = cur.fetchall()
        for p, n in fallas:
            print(f"{'✓' if n == 0 else '✗'} {p}: {n}")
        if any(n for _, n in fallas):
            raise SystemExit("La validación falló; se revierte la carga.")
        TABLERO.mkdir(parents=True, exist_ok=True)
        with open(TABLERO / "agg_dashboard.csv", "w", encoding="utf-8") as f:
            cur.copy_expert("COPY (SELECT *, latitud || ',' || longitud AS coordenadas FROM dw.agg_dashboard ORDER BY fecha) TO STDOUT WITH (FORMAT csv, HEADER)", f)
        for t in ["fact_flights", *dims, "agg_dashboard"]:
            cur.execute(f"SELECT COUNT(*), pg_size_pretty(pg_total_relation_size('dw.{t}')) FROM dw.{t}")
            print(t, *cur.fetchone())


if __name__ == "__main__":
    main()
