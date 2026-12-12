-- =====================================================================
-- 02 · Índices y tablas del dashboard. Ejecutar DESPUÉS de la carga.
-- Las tablas guardan sumas y conteos. Los porcentajes y promedios se
-- calculan en Looker Studio: SUM(numerador) / SUM(denominador).
-- Puntualidad (K1), igual que el EDA: puntuales / completados, es decir,
-- sin contar los vuelos cancelados ni los desviados.
-- Si se recargan los datos: REFRESH MATERIALIZED VIEW <nombre>;
-- =====================================================================

CREATE INDEX ix_flights_fecha    ON fact_flights (fecha_id);
CREATE INDEX ix_flights_airline  ON fact_flights (airline_id, fecha_id);
CREATE INDEX ix_flights_origen   ON fact_flights (origin_airport_id, fecha_id);
CREATE INDEX ix_flights_destino  ON fact_flights (destination_airport_id, fecha_id);

-- ---------------------------------------------------------------------
-- A. Mes + aerolínea + aeropuerto
-- Columnas lleg_*: vuelos cuyo DESTINO es el aeropuerto.
-- Columnas sal_*:  vuelos cuyo ORIGEN es el aeropuerto.
-- Cada vuelo cuenta una vez en lleg_* y una en sal_*. Nunca sumarlas entre sí.
-- ---------------------------------------------------------------------
CREATE MATERIALIZED VIEW agg_dash_aeropuerto_mes AS
WITH llegadas AS (
  SELECT f.fecha_id / 100 AS anio_mes, f.airline_id, f.destination_airport_id AS airport_id,
         count(*)                                              AS lleg_programadas,
         count(*) FILTER (WHERE f.llegada_retrasada = 0)       AS lleg_puntuales,
         count(f.retraso_llegada)                              AS lleg_completadas,
         count(*) FILTER (WHERE f.llegada_retrasada = 1)       AS lleg_retrasadas,
         sum(f.cancelado)                                      AS lleg_canceladas,
         sum(f.desviado)                                       AS lleg_desviadas,
         sum(f.retraso_total)                                  AS lleg_min_retraso,
         sum(f.retraso_total) FILTER (WHERE f.llegada_retrasada = 1) AS lleg_min_retraso_15,
         count(*) FILTER (WHERE f.categoria_retraso = '15-29 min')     AS lleg_r15_29,
         count(*) FILTER (WHERE f.categoria_retraso = '30-59 min')     AS lleg_r30_59,
         count(*) FILTER (WHERE f.categoria_retraso = '60-119 min')    AS lleg_r60_119,
         count(*) FILTER (WHERE f.categoria_retraso = '120 min o más') AS lleg_r120_mas,
         sum(f.min_aerolinea)    AS min_aerolinea,
         sum(f.min_clima)        AS min_clima,
         sum(f.min_nas)          AS min_nas,
         sum(f.min_seguridad)    AS min_seguridad,
         sum(f.min_avion_previo) AS min_avion_previo,
         count(*) FILTER (WHERE f.duracion_real IS NOT NULL AND f.duracion_programada IS NOT NULL) AS dur_vuelos,
         sum(f.duracion_programada) FILTER (WHERE f.duracion_real IS NOT NULL)       AS dur_min_programada,
         sum(f.duracion_real) FILTER (WHERE f.duracion_programada IS NOT NULL)       AS dur_min_real,
         count(f.taxi_llegada)   AS taxi_lleg_vuelos,
         sum(f.taxi_llegada)     AS taxi_lleg_min
  FROM fact_flights f
  GROUP BY 1, 2, 3
), salidas AS (
  SELECT f.fecha_id / 100 AS anio_mes, f.airline_id, f.origin_airport_id AS airport_id,
         count(*)                                       AS sal_programadas,
         count(*) FILTER (WHERE f.cancelado = 0)        AS sal_operadas,
         count(*) FILTER (WHERE f.salida_retrasada = 1) AS sal_retrasadas,
         count(f.taxi_salida)                           AS taxi_sal_vuelos,
         sum(f.taxi_salida)                             AS taxi_sal_min
  FROM fact_flights f
  GROUP BY 1, 2, 3
)
SELECT to_date(anio_mes::text, 'YYYYMM') AS mes,
       al.nombre_aerolinea, al.codigo_aerolinea,
       ap.codigo_iata, ap.nombre_aeropuerto, ap.ciudad, ap.estado, ap.region,
       ap.latitud, ap.longitud,
       coalesce(lleg_programadas, 0)    AS lleg_programadas,
       coalesce(lleg_puntuales, 0)      AS lleg_puntuales,
       coalesce(lleg_completadas, 0)    AS lleg_completadas,
       coalesce(lleg_retrasadas, 0)     AS lleg_retrasadas,
       coalesce(lleg_canceladas, 0)     AS lleg_canceladas,
       coalesce(lleg_desviadas, 0)      AS lleg_desviadas,
       coalesce(lleg_min_retraso, 0)    AS lleg_min_retraso,
       coalesce(lleg_min_retraso_15, 0) AS lleg_min_retraso_15,
       coalesce(lleg_r15_29, 0)         AS lleg_r15_29,
       coalesce(lleg_r30_59, 0)         AS lleg_r30_59,
       coalesce(lleg_r60_119, 0)        AS lleg_r60_119,
       coalesce(lleg_r120_mas, 0)       AS lleg_r120_mas,
       coalesce(min_aerolinea, 0)       AS min_aerolinea,
       coalesce(min_clima, 0)           AS min_clima,
       coalesce(min_nas, 0)             AS min_nas,
       coalesce(min_seguridad, 0)       AS min_seguridad,
       coalesce(min_avion_previo, 0)    AS min_avion_previo,
       coalesce(dur_vuelos, 0)          AS dur_vuelos,
       coalesce(dur_min_programada, 0)  AS dur_min_programada,
       coalesce(dur_min_real, 0)        AS dur_min_real,
       coalesce(taxi_lleg_vuelos, 0)    AS taxi_lleg_vuelos,
       coalesce(taxi_lleg_min, 0)       AS taxi_lleg_min,
       coalesce(sal_programadas, 0)     AS sal_programadas,
       coalesce(sal_operadas, 0)        AS sal_operadas,
       coalesce(sal_retrasadas, 0)      AS sal_retrasadas,
       coalesce(taxi_sal_vuelos, 0)     AS taxi_sal_vuelos,
       coalesce(taxi_sal_min, 0)        AS taxi_sal_min
FROM llegadas
FULL JOIN salidas USING (anio_mes, airline_id, airport_id)
JOIN dim_airline al USING (airline_id)
JOIN dim_airport ap USING (airport_id);

-- ---------------------------------------------------------------------
-- B. Mes + día de semana + franja (salida programada) + aerolínea +
--    periodo festivo (ventana de ±3 días, como el EDA)
-- ---------------------------------------------------------------------
CREATE MATERIALIZED VIEW agg_dash_patron_horario AS
SELECT to_date((f.fecha_id / 100)::text, 'YYYYMM') AS mes,
       d.dia_semana, d.nombre_dia,
       h.franja_orden, h.franja_horaria,
       al.nombre_aerolinea, al.codigo_aerolinea,
       d.periodo_festivo,
       count(*)                                        AS vuelos_programados,
       count(*) FILTER (WHERE f.llegada_retrasada = 0) AS vuelos_puntuales,
       count(f.retraso_llegada)                        AS vuelos_completados,
       count(*) FILTER (WHERE f.llegada_retrasada = 1) AS vuelos_retrasados,
       sum(f.cancelado)                                AS vuelos_cancelados,
       coalesce(sum(f.retraso_total), 0)               AS min_retraso
FROM fact_flights f
JOIN dim_fecha   d  ON d.fecha_id   = f.fecha_id
JOIN dim_hora    h  ON h.hora_id    = f.hora_salida_id
JOIN dim_airline al ON al.airline_id = f.airline_id
GROUP BY 1, 2, 3, 4, 5, 6, 7, 8;

-- ---------------------------------------------------------------------
-- C. Día + aeropuerto con clima (solo los aeropuertos de fact_clima_diario)
-- Las llegadas usan la fecha de salida del vuelo, como en BTS: un vuelo
-- nocturno que aterriza al día siguiente cuenta en el día en que salió.
-- ---------------------------------------------------------------------
CREATE MATERIALIZED VIEW agg_dash_clima_diario AS
WITH llegadas AS (
  SELECT fecha_id, destination_airport_id AS airport_id,
         count(*) AS lleg_programadas, count(retraso_llegada) AS lleg_completadas,
         count(*) FILTER (WHERE llegada_retrasada = 1) AS lleg_retrasadas,
         sum(min_clima) AS min_clima
  FROM fact_flights GROUP BY 1, 2
), salidas AS (
  SELECT fecha_id, origin_airport_id AS airport_id,
         count(*) AS sal_programadas, count(*) FILTER (WHERE cancelado = 0) AS sal_operadas,
         count(*) FILTER (WHERE salida_retrasada = 1) AS sal_retrasadas,
         sum(cancelado) AS sal_canceladas,
         count(*) FILTER (WHERE cancelacion_id = 2) AS sal_canceladas_clima
  FROM fact_flights GROUP BY 1, 2
)
SELECT d.fecha, ap.codigo_iata, ap.nombre_aeropuerto, ap.estado, ap.region,
       c.precipitacion_mm, c.nieve_mm, c.temp_min_c, c.temp_max_c, c.viento_medio_kmh,
       coalesce(l.lleg_programadas, 0)     AS lleg_programadas,
       coalesce(l.lleg_completadas, 0)     AS lleg_completadas,
       coalesce(l.lleg_retrasadas, 0)      AS lleg_retrasadas,
       coalesce(l.min_clima, 0)            AS min_clima,
       coalesce(s.sal_programadas, 0)      AS sal_programadas,
       coalesce(s.sal_operadas, 0)         AS sal_operadas,
       coalesce(s.sal_retrasadas, 0)       AS sal_retrasadas,
       coalesce(s.sal_canceladas, 0)       AS sal_canceladas,
       coalesce(s.sal_canceladas_clima, 0) AS sal_canceladas_clima
FROM fact_clima_diario c
JOIN dim_fecha   d  ON d.fecha_id    = c.fecha_id
JOIN dim_airport ap ON ap.airport_id = c.airport_id
LEFT JOIN llegadas l ON l.fecha_id = c.fecha_id AND l.airport_id = c.airport_id
LEFT JOIN salidas  s ON s.fecha_id = c.fecha_id AND s.airport_id = c.airport_id;
