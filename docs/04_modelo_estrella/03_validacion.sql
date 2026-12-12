-- =====================================================================
-- 03 · Validación. Cada fila debe decir OK.
-- Guardar el resultado como evidencia (criterio de aceptación 3).
-- =====================================================================
WITH f AS (
  SELECT count(*) AS n,
         count(*) FILTER (WHERE llegada_retrasada = 0) AS puntuales,
         count(*) FILTER (WHERE llegada_retrasada = 1) AS retrasados,
         coalesce(sum(cancelado), 0) AS cancelados,
         coalesce(sum(retraso_total), 0) AS minutos,
         count(*) FILTER (WHERE salida_retrasada = 1) AS sal_retrasadas,
         count(*) FILTER (WHERE cancelado = 1 AND desviado = 1) AS doble_estado,
         count(*) FILTER (WHERE (cancelado = 1) <> (estado_vuelo = 'Cancelado')
                             OR (desviado  = 1) <> (estado_vuelo = 'Desviado')) AS estado_mal,
         count(*) FILTER (WHERE (cancelado = 1) <> (cancelacion_id <> 0)) AS motivo_mal,
         count(*) FILTER (WHERE (retraso_llegada >= 15) <> (llegada_retrasada = 1)) AS indicador_mal,
         count(*) FILTER (WHERE llegada_retrasada = 1 AND
           min_aerolinea + min_clima + min_nas + min_seguridad + min_avion_previo
             <> retraso_llegada) AS causas_mal
  FROM fact_flights
), a AS (
  SELECT sum(lleg_programadas) AS n, sum(sal_programadas) AS n_sal, sum(lleg_puntuales) AS puntuales,
         sum(lleg_retrasadas) AS retrasados, sum(lleg_canceladas) AS cancelados,
         sum(lleg_min_retraso) AS minutos, sum(sal_retrasadas) AS sal_retrasadas,
         sum(lleg_r15_29 + lleg_r30_59 + lleg_r60_119 + lleg_r120_mas) AS rangos
  FROM agg_dash_aeropuerto_mes
), p AS (
  SELECT sum(vuelos_programados) AS n, sum(vuelos_puntuales) AS puntuales,
         sum(vuelos_cancelados) AS cancelados, sum(min_retraso) AS minutos
  FROM agg_dash_patron_horario
), dup AS (
  SELECT count(*) AS n FROM (
    SELECT 1 FROM fact_flights
    GROUP BY fecha_id, airline_id, numero_vuelo, origin_airport_id,
             destination_airport_id, salida_programada_utc, hora_salida_id
    HAVING count(*) > 1) x
), r(orden, prueba, esperado, obtenido) AS (
  SELECT 1, 'Total de vuelos: aeropuerto (llegadas)', f.n, a.n FROM f, a UNION ALL
  SELECT 2, 'Total de vuelos: aeropuerto (salidas)', f.n, a.n_sal FROM f, a UNION ALL
  SELECT 3, 'Total de vuelos: patrón horario', f.n, p.n FROM f, p UNION ALL
  SELECT 4, 'Vuelos puntuales: aeropuerto', f.puntuales, a.puntuales FROM f, a UNION ALL
  SELECT 5, 'Vuelos puntuales: patrón horario', f.puntuales, p.puntuales FROM f, p UNION ALL
  SELECT 6, 'Vuelos cancelados: aeropuerto', f.cancelados, a.cancelados FROM f, a UNION ALL
  SELECT 7, 'Vuelos cancelados: patrón horario', f.cancelados, p.cancelados FROM f, p UNION ALL
  SELECT 8, 'Minutos de retraso: aeropuerto', f.minutos, a.minutos FROM f, a UNION ALL
  SELECT 9, 'Minutos de retraso: patrón horario', f.minutos, p.minutos FROM f, p UNION ALL
  SELECT 10, 'Salidas retrasadas: aeropuerto', f.sal_retrasadas, a.sal_retrasadas FROM f, a UNION ALL
  SELECT 11, 'Los 4 rangos suman las llegadas retrasadas', f.retrasados, a.rangos FROM f, a UNION ALL
  SELECT 12, 'Vuelos duplicados', 0, dup.n FROM dup UNION ALL
  SELECT 13, 'Vuelos cancelados y desviados a la vez', 0, f.doble_estado FROM f UNION ALL
  SELECT 14, 'estado_vuelo no coincide con los indicadores', 0, f.estado_mal FROM f UNION ALL
  SELECT 15, 'Motivo de cancelación no coincide', 0, f.motivo_mal FROM f UNION ALL
  SELECT 16, 'Indicador de 15 min no coincide con los minutos', 0, f.indicador_mal FROM f UNION ALL
  SELECT 17, 'Causas no suman el retraso de llegada', 0, f.causas_mal FROM f
)
SELECT prueba, esperado, obtenido,
       CASE WHEN esperado = obtenido THEN 'OK' ELSE 'REVISAR' END AS resultado
FROM r ORDER BY orden;
