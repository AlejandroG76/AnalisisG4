-- =====================================================================
-- 04 · Comparación con las cifras del EDA (Data Analyst).
-- Ejecutar con los 132 meses cargados. Cada fila debe decir OK.
-- Referencias: docs/02_data_understanding/hallazgos_eda.md y
-- reports/tablas/f2_kpis_por_anio.csv
-- K1 = puntuales / completados (sin cancelados ni desviados)
-- =====================================================================
WITH a AS (
  SELECT sum(lleg_programadas)  AS programados,
         sum(lleg_canceladas)   AS cancelados,
         sum(lleg_desviadas)    AS desviados,
         sum(lleg_completadas)  AS completados,
         sum(lleg_puntuales)    AS puntuales,
         sum(lleg_min_retraso)  AS minutos
  FROM agg_dash_aeropuerto_mes
), r(orden, prueba, esperado, obtenido, tolerancia) AS (
  SELECT 1, 'Vuelos programados 2012-2022', 67438521::numeric, programados::numeric, 0 FROM a UNION ALL
  SELECT 2, 'Vuelos completados (ni cancelados ni desviados)', 65924134, completados, 0 FROM a UNION ALL
  SELECT 3, '% cancelados', 2.0, round(100.0 * cancelados / programados, 1), 0 FROM a UNION ALL
  SELECT 4, '% desviados', 0.2, round(100.0 * desviados / programados, 1), 0 FROM a UNION ALL
  SELECT 5, '% puntual (K1)', 81.6, round(100.0 * puntuales / completados, 1), 0 FROM a UNION ALL
  SELECT 6, 'Retraso medio de llegada (min)', 12.6, round(minutos::numeric / completados, 1), 0.1 FROM a
)
SELECT prueba, esperado, obtenido,
       CASE WHEN abs(esperado - obtenido) <= tolerancia THEN 'OK' ELSE 'REVISAR' END AS resultado
FROM r ORDER BY orden;

-- % puntual por año: comparar columna por columna con f2_kpis_por_anio.csv
-- (por ejemplo, 2019 = 80.9 y 2022 = 78.9)
SELECT extract(year FROM mes)::int AS anio,
       sum(lleg_programadas) AS programados,
       round(100.0 * sum(lleg_canceladas) / sum(lleg_programadas), 2) AS pct_cancelados,
       round(100.0 * sum(lleg_desviadas)  / sum(lleg_programadas), 2) AS pct_desviados,
       round(100.0 * sum(lleg_puntuales)  / sum(lleg_completadas), 1) AS otp,
       round(sum(lleg_min_retraso)::numeric / sum(lleg_completadas), 1) AS retraso_medio_llegada
FROM agg_dash_aeropuerto_mes
GROUP BY 1 ORDER BY 1;
