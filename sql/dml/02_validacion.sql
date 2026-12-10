-- Todas las columnas "fallas" deben dar 0.
SELECT 'total vs agregado' AS prueba,
       (SELECT COUNT(*) FROM dw.fact_flights) - (SELECT SUM(vuelos) FROM dw.agg_dashboard) AS fallas
UNION ALL
SELECT 'puntuales vs agregado',
       (SELECT COUNT(*) FROM dw.fact_flights WHERE llegada_puntual) - (SELECT SUM(puntuales) FROM dw.agg_dashboard)
UNION ALL
SELECT 'minutos de retraso vs agregado',
       (SELECT SUM(retraso_total)::bigint FROM dw.fact_flights) - (SELECT SUM(min_retraso)::bigint FROM dw.agg_dashboard)
UNION ALL
SELECT 'puntual con 15+ min', COUNT(*) FROM dw.fact_flights WHERE llegada_puntual AND retraso_llegada >= 15
UNION ALL
SELECT 'cancelado marcado puntual', COUNT(*) FROM dw.fact_flights WHERE llegada_puntual AND estado_vuelo <> 'Completado'
UNION ALL
SELECT 'cancelado sin motivo', COUNT(*) FROM dw.fact_flights WHERE (estado_vuelo = 'Cancelado') <> (cancelacion_id <> '-')
UNION ALL
SELECT 'dias sin vuelos',
       (SELECT COUNT(*) FROM dw.dim_fecha) - (SELECT COUNT(DISTINCT fecha_id) FROM dw.fact_flights);
