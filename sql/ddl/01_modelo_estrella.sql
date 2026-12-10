-- Modelo estrella · Grupo 4 · granularidad de fact_flights: 1 fila = 1 vuelo programado.
CREATE SCHEMA IF NOT EXISTS dw;

CREATE TABLE IF NOT EXISTS dw.dim_airline (
    airline_id   SMALLINT PRIMARY KEY,
    codigo       VARCHAR(3) NOT NULL UNIQUE,
    nombre       TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS dw.dim_airport (
    airport_id   INTEGER PRIMARY KEY,          -- AirportID de BTS, estable en el tiempo
    codigo_iata  CHAR(3) NOT NULL,
    nombre       TEXT,
    ciudad       TEXT NOT NULL,
    estado       CHAR(2) NOT NULL,
    region       TEXT NOT NULL,
    latitud      DOUBLE PRECISION NOT NULL,
    longitud     DOUBLE PRECISION NOT NULL,
    zona_horaria TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS dw.dim_fecha (
    fecha_id     INTEGER PRIMARY KEY,          -- AAAAMMDD
    fecha        DATE NOT NULL UNIQUE,
    anio         SMALLINT NOT NULL,
    trimestre    SMALLINT NOT NULL,
    mes          SMALLINT NOT NULL,
    nombre_mes   TEXT NOT NULL,
    semana       SMALLINT NOT NULL,
    dia          SMALLINT NOT NULL,
    dia_semana   SMALLINT NOT NULL,            -- 1 = lunes
    nombre_dia   TEXT NOT NULL,
    es_festivo   BOOLEAN NOT NULL,
    nombre_festivo TEXT
);

CREATE TABLE IF NOT EXISTS dw.dim_hora (
    hora_id      SMALLINT PRIMARY KEY,         -- 0 a 23, hora local programada de salida
    franja       TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS dw.dim_cancelacion (
    cancelacion_id CHAR(1) PRIMARY KEY,        -- '-' = no cancelado
    motivo         TEXT NOT NULL
);

-- Junk dimension: datos propios del vuelo que no son medidas.
CREATE TABLE IF NOT EXISTS dw.dim_estado (
    estado_id    SMALLINT PRIMARY KEY,
    estado_vuelo TEXT NOT NULL,
    categoria_retraso TEXT NOT NULL,
    UNIQUE (estado_vuelo, categoria_retraso)
);

CREATE TABLE IF NOT EXISTS dw.fact_flights (
    flight_id              BIGINT PRIMARY KEY,
    airline_id             SMALLINT NOT NULL REFERENCES dw.dim_airline,
    origin_airport_id      INTEGER  NOT NULL REFERENCES dw.dim_airport,
    destination_airport_id INTEGER  NOT NULL REFERENCES dw.dim_airport,
    fecha_id               INTEGER  NOT NULL REFERENCES dw.dim_fecha,
    hora_id                SMALLINT NOT NULL REFERENCES dw.dim_hora,
    cancelacion_id         CHAR(1)  NOT NULL REFERENCES dw.dim_cancelacion,
    estado_id              SMALLINT NOT NULL REFERENCES dw.dim_estado,
    numero_vuelo           INTEGER  NOT NULL,
    matricula              TEXT,
    estado_vuelo           TEXT NOT NULL,
    salida_prog_utc        TIMESTAMPTZ NOT NULL,
    llegada_prog_utc       TIMESTAMPTZ NOT NULL,
    retraso_salida         SMALLINT,               -- minutos; negativo = adelanto
    retraso_llegada        SMALLINT,
    retraso_total          SMALLINT,               -- retraso_llegada con mínimo 0
    llegada_puntual        BOOLEAN NOT NULL,   -- K1: llegó con menos de 15 min de retraso
    distancia              SMALLINT NOT NULL CHECK (distancia > 0),
    duracion_prog          SMALLINT,
    duracion_real          SMALLINT,
    taxi_salida            SMALLINT,
    taxi_llegada           SMALLINT,
    retraso_aerolinea      SMALLINT,
    retraso_clima          SMALLINT,
    retraso_nas            SMALLINT,
    retraso_seguridad      SMALLINT,
    retraso_avion_previo   SMALLINT
);
