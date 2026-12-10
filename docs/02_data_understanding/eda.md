# Fase 2 — Análisis exploratorio y visualización

**Datos:** 6,096,762 vuelos de 2012, 15 aerolíneas y 312 aeropuertos de origen. Cifras en `reports/eda_metricas.json`.

**Puntualidad:** definición del DOT. Puntual es llegar con menos de 15 min de retraso; los cancelados y desviados cuentan como no puntuales.

## Panorama

| Indicador | 2012 |
|---|---|
| Puntualidad (K1) | 81.85 % |
| Llegadas retrasadas, sobre vuelos completados | 16.90 % |
| Cancelados | 1.29 % |
| Retraso medio de los vuelos retrasados | 56 min |

![Distribución](../../reports/figures/fase2_distribucion_retrasos.png)

La mitad de los vuelos llega 5 min antes o más, pero 5 % llega con 59 min o más de retraso. Por eso la media engaña y conviene mirar porcentajes.

## O1 · Aeropuertos (PN-01, PN-02)

![Aeropuertos](../../reports/figures/fase2_top10_aeropuertos.png)

- **San Francisco (28.1 %) y Newark (28.0 %)** están muy por encima del resto. El tercero, Tulsa, tiene 21.1 %.
- En San Francisco, Newark y LaGuardia, entre 40 % y 50 % de los minutos se atribuyen al sistema aéreo (NAS). En los pequeños del ranking pesan la aerolínea y el avión anterior.
- Se comparan los 87 aeropuertos con al menos 10,000 llegadas. Los 10 peores suman 11.6 % de los vuelos retrasados.

## O2 · Estacionalidad (PN-03, PN-04, PN-12)

![Mes](../../reports/figures/fase2_puntualidad_mes.png)

- **Peores meses:** julio (76.0 %) y diciembre (76.6 %). **Mejores:** abril (86.3 %) y febrero (86.2 %).

![Día y hora](../../reports/figures/fase2_calor_dia_hora.png)

- **La hora pesa más que el mes o la aerolínea:** se retrasa 7.5 % de los vuelos de las 5 h y 24.2 % de los de las 20 h. La V de Cramér es 0.14 para la hora, 0.09 para la aerolínea, 0.09 para el mes y 0.04 para el día.
- **No todos los festivos son malos:** la puntualidad fue de 69.0 % en Navidad y Año Nuevo, pero de 87.0 % en Acción de Gracias, frente a 82.3 % el resto del año.
- Los vuelos duran en promedio 4.6 min menos de lo programado, y los largos recuperan más (7.2 min por encima de 1,500 millas, 3.5 por debajo de 500).

Con millones de vuelos casi toda diferencia es estadísticamente significativa, así que se compara el tamaño del efecto.

## O3 · Aerolíneas (PN-05, PN-06)

![Aerolíneas](../../reports/figures/fase2_ranking_aerolineas.png)

- **Mejores:** Hawaiian (93.4 %), Alaska (87.5 %) y AirTran (87.1 %). **Peores:** ExpressJet y American (76.9 %) y United (77.4 %).
- La comparación no ajusta por ruta ni aeropuerto: Hawaiian opera sobre todo en Hawái, donde están 4 de los 5 aeropuertos más puntuales.

![Causas](../../reports/figures/fase2_causas_aerolinea.png)

## O4 · Causas y geografía (PN-07, PN-08)

- **El retraso se contagia:** 41.4 % de los minutos viene de que el avión anterior llegó tarde, 31.9 % de la aerolínea, 22.5 % del sistema aéreo y 4.0 % de clima extremo.
- El 4 % **subestima el clima**: el mal tiempo no extremo se registra dentro de NAS.
- En cancelaciones el clima es la primera causa, con 42.6 %. El 29 y 30 de octubre, con el huracán Sandy, se canceló más de 25 % de los vuelos.
- El sistema aéreo pesa más en el Noreste (32.5 % de los minutos) que en el resto (cerca de 20–23 %).
- **Pendiente:** correlación con lluvia y nieve (PN-08), que requiere datos de clima.

## Correlaciones

![Correlación](../../reports/figures/fase2_correlacion.png)

El retraso de salida explica casi todo el de llegada (Pearson 0.94), pero se conoce demasiado tarde para predecir. La distancia casi no se relaciona con el retraso.

## O5 · COVID

No se puede responder con 2012. Requiere 2019–2022.
