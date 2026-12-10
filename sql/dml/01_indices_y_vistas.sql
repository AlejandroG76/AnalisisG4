-- Se ejecuta después de la carga masiva.
CREATE INDEX IF NOT EXISTS ix_fact_fecha   ON dw.fact_flights (fecha_id);
CREATE INDEX IF NOT EXISTS ix_fact_airline ON dw.fact_flights (airline_id);
CREATE INDEX IF NOT EXISTS ix_fact_origen  ON dw.fact_flights (origin_airport_id);
CREATE INDEX IF NOT EXISTS ix_fact_destino ON dw.fact_flights (destination_airport_id);

-- Tabla agregada del dashboard: día × aerolínea × aeropuerto de LLEGADA. Solo sumas y conteos,
-- para que cualquier KPI se recalcule bien con cualquier filtro.
DROP TABLE IF EXISTS dw.agg_dashboard;
CREATE TABLE dw.agg_dashboard AS
SELECT d.fecha, al.codigo AS aerolinea_cod, al.nombre AS aerolinea,
       ap.codigo_iata AS aeropuerto_cod, ap.ciudad, ap.estado, ap.region, ap.latitud, ap.longitud,
       COUNT(*)                                             AS vuelos,
       COUNT(*) FILTER (WHERE f.llegada_puntual)            AS puntuales,
       COUNT(*) FILTER (WHERE f.estado_vuelo = 'Completado') AS completados,
       COUNT(*) FILTER (WHERE f.estado_vuelo = 'Cancelado') AS cancelados,
       COUNT(*) FILTER (WHERE f.estado_vuelo = 'Desviado')  AS desviados,
       COUNT(*) FILTER (WHERE e.categoria_retraso = 'Leve (15-44)')      AS leves,
       COUNT(*) FILTER (WHERE e.categoria_retraso = 'Moderado (45-119)') AS moderados,
       COUNT(*) FILTER (WHERE e.categoria_retraso = 'Severo (120+)')     AS severos,
       COALESCE(SUM(f.retraso_total), 0)                    AS min_retraso,
       COALESCE(SUM(f.duracion_prog) FILTER (WHERE f.estado_vuelo = 'Completado'), 0) AS min_programados,
       COALESCE(SUM(f.duracion_real), 0)                    AS min_reales,
       COALESCE(SUM(f.retraso_aerolinea), 0)                AS min_aerolinea,
       COALESCE(SUM(f.retraso_avion_previo), 0)             AS min_avion_previo,
       COALESCE(SUM(f.retraso_nas), 0)                      AS min_nas,
       COALESCE(SUM(f.retraso_clima), 0)                    AS min_clima,
       COALESCE(SUM(f.retraso_seguridad), 0)                AS min_seguridad
FROM dw.fact_flights f
JOIN dw.dim_fecha d    USING (fecha_id)
JOIN dw.dim_airline al USING (airline_id)
JOIN dw.dim_estado e   USING (estado_id)
JOIN dw.dim_airport ap ON ap.airport_id = f.destination_airport_id
GROUP BY 1, 2, 3, 4, 5, 6, 7, 8, 9;

ANALYZE;
