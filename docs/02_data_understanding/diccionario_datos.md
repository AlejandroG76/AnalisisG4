# Diccionario de datos — flights_clean_v0.1

Generado por `etl/03_eda.py`; no editar a mano. **Cobertura:** 2012-01-01 a 2012-12-31 · **Filas:** 6,096,762 · **Granularidad:** 1 fila = 1 vuelo programado · **Clave:** `flight_id`

Las horas `hhmm` están en hora local del aeropuerto. La justificación completa de cada campo está en [seleccion_columnas.md](seleccion_columnas.md).

| Campo | Origen | Tipo | % nulos | Descripción y uso |
|---|---|---|---|---|
| `Year` | BTS | int64 | 0.00 | Estacionalidad (O2) y `dim_fecha` |
| `Quarter` | BTS | int64 | 0.00 | Estacionalidad (O2) y `dim_fecha` |
| `Month` | BTS | int64 | 0.00 | Estacionalidad (O2) y `dim_fecha` |
| `DayofMonth` | BTS | int64 | 0.00 | Estacionalidad (O2) y `dim_fecha` |
| `DayOfWeek` | BTS | int64 | 0.00 | Estacionalidad (O2) y `dim_fecha` |
| `FlightDate` | BTS | datetime64[ns] | 0.00 | Clave de fecha y `fecha_id` |
| `Reporting_Airline` | BTS | object | 0.00 | Código único de aerolínea. Clave hacia `L_UNIQUE_CARRIERS` (O3) |
| `DOT_ID_Reporting_Airline` | BTS | int64 | 0.00 | Identificador estable de la aerolínea a lo largo de los años |
| `Tail_Number` | BTS | object | 0.25 | Matrícula del avión, para rastrear retrasos en cadena (`LateAircraftDelay`) |
| `Flight_Number_Reporting_Airline` | BTS | int64 | 0.00 | Número de vuelo. Forma parte de la clave natural del vuelo |
| `OriginAirportID` | BTS | int64 | 0.00 | ID estable del aeropuerto. Clave hacia `L_AIRPORT_ID` y `dim_airport` |
| `Origin` | BTS | object | 0.00 | Código IATA, para unir con coordenadas y clima |
| `OriginCityName` | BTS | object | 0.00 | Etiquetas del dashboard |
| `OriginState` | BTS | object | 0.00 | Análisis geográfico por región (O4) |
| `DestAirportID` | BTS | int64 | 0.00 | ID estable del aeropuerto. Clave hacia `L_AIRPORT_ID` y `dim_airport` |
| `Dest` | BTS | object | 0.00 | Código IATA, para unir con coordenadas y clima |
| `DestCityName` | BTS | object | 0.00 | Etiquetas del dashboard |
| `DestState` | BTS | object | 0.00 | Análisis geográfico por región (O4) |
| `CRSDepTime` | BTS | object | 0.00 | Hora de salida programada (local) |
| `DepTime` | BTS | object | 1.24 | Hora de salida real. Sirve para comparar lo programado con lo real |
| `DepDelay` | BTS | float64 | 1.24 | Retraso de salida (`retraso_salida` en la tabla de hechos) |
| `DepDelayMinutes` | BTS | float64 | 1.24 | Retraso de salida (`retraso_salida` en la tabla de hechos) |
| `DepDel15` | BTS | float64 | 1.24 | Indicador de salida retrasada (K2) |
| `DepTimeBlk` | BTS | object | 0.00 | Franja horaria (O2) |
| `TaxiOut` | BTS | float64 | 1.28 | Congestión en el aeropuerto de origen (K10) |
| `WheelsOff` | BTS | object | 1.28 | Congestión en el aeropuerto de origen (K10) |
| `WheelsOn` | BTS | object | 1.33 | Congestión en el aeropuerto de destino |
| `TaxiIn` | BTS | float64 | 1.33 | Congestión en el aeropuerto de destino |
| `CRSArrTime` | BTS | object | 0.00 | Hora de llegada programada y real |
| `ArrTime` | BTS | object | 1.33 | Hora de llegada programada y real |
| `ArrDelay` | BTS | float64 | 1.50 | Retraso de llegada (`retraso_llegada` en la tabla de hechos) |
| `ArrDelayMinutes` | BTS | float64 | 1.50 | Retraso de llegada (`retraso_llegada` en la tabla de hechos) |
| `ArrDel15` | BTS | float64 | 1.50 | **Variable objetivo del modelo** (O6) y base del OTP (K1) |
| `ArrTimeBlk` | BTS | object | 0.00 | Franja horaria de llegada |
| `Cancelled` | BTS | float64 | 0.00 | Tasa de cancelación (K3) y `estado_vuelo` |
| `CancellationCode` | BTS | object | 98.71 | Motivo: A = aerolínea, B = clima, C = NAS, D = seguridad. Clave hacia `L_CANCELLATION` |
| `Diverted` | BTS | float64 | 0.00 | Tasa de desvío (K4) y `estado_vuelo` |
| `DivAirportLandings` | BTS | float64 | 0.00 | Resultado del desvío |
| `DivReachedDest` | BTS | float64 | 99.79 | Resultado del desvío |
| `DivArrDelay` | BTS | float64 | 99.83 | Resultado del desvío |
| `DivDistance` | BTS | float64 | 99.97 | Resultado del desvío |
| `Div1Airport` | BTS | object | 99.78 | Primer aeropuerto alterno |
| `CRSElapsedTime` | BTS | float64 | 0.00 | Duración programada vs. real (K8, dashboard #4) |
| `ActualElapsedTime` | BTS | float64 | 1.50 | Duración programada vs. real (K8, dashboard #4) |
| `AirTime` | BTS | float64 | 1.50 | Duración programada vs. real (K8, dashboard #4) |
| `Flights` | BTS | float64 | 0.00 | Conteo de vuelos (siempre 1) |
| `Distance` | BTS | float64 | 0.00 | `distancia` en la tabla de hechos y segmentación por distancia |
| `DistanceGroup` | BTS | float64 | 0.00 | `distancia` en la tabla de hechos y segmentación por distancia |
| `CarrierDelay` | BTS | float64 | 83.35 | Minutos atribuibles a la aerolínea |
| `WeatherDelay` | BTS | float64 | 83.35 | Minutos por clima extremo (O4) |
| `NASDelay` | BTS | float64 | 83.35 | Minutos atribuibles al sistema nacional de aviación (tráfico, clima no extremo) |
| `SecurityDelay` | BTS | float64 | 83.35 | Minutos por seguridad |
| `LateAircraftDelay` | BTS | float64 | 83.35 | Minutos por llegada tardía del avión anterior |
| `FirstDepTime` | BTS | object | 99.46 | Primera salida de puerta cuando el avión regresó a ella |
| `TotalAddGTime` | BTS | float64 | 99.46 | Tiempo total añadido por regresos a puerta |
| `LongestAddGTime` | BTS | float64 | 99.46 | Regreso a puerta más largo |
| `flight_id` | Derivado | int64 | 0.00 | Identificador único del vuelo (AAAAMM + orden dentro del mes) |
| `fecha_id` | Derivado | int64 | 0.00 | Clave de fecha AAAAMMDD |
| `semana` | Derivado | int64 | 0.00 | Semana ISO |
| `trimestre` | Derivado | int32 | 0.00 | Trimestre del año |
| `es_festivo` | Derivado | bool | 0.00 | Verdadero si la fecha es festivo federal de EE. UU. |
| `hora_salida` | Derivado | int64 | 0.00 | Hora local programada de salida (0-23) |
| `franja_horaria` | Derivado | object | 0.00 | Madrugada 0-5, Mañana 6-11, Tarde 12-17, Noche 18-23 |
| `estado_vuelo` | Derivado | object | 0.00 | Completado, Cancelado o Desviado |
| `retraso_total` | Derivado | float64 | 1.50 | Minutos de llegada tarde; los adelantos cuentan 0 |
| `categoria_retraso` | Derivado | object | 0.00 | A tiempo (<15), Leve (15-44), Moderado (45-119), Severo (120+), Sin llegada regular |
| `salida_prog_utc` | Derivado | datetime64[ns, UTC] | 0.00 | Salida programada en UTC |
| `llegada_prog_utc` | Derivado | datetime64[ns, UTC] | 0.00 | Llegada programada en UTC |
| `salida_real_utc` | Derivado | datetime64[ns, UTC] | 1.24 | Salida real en UTC |
| `llegada_real_utc` | Derivado | datetime64[ns, UTC] | 1.50 | Llegada real en UTC |
