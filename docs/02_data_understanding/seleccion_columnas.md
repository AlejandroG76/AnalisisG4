# Fase 2 — Selección de columnas y justificación

Grupo 4 · Fuente: BTS *Reporting Carrier On-Time Performance (1987–present)* · Versión 0.1 · Responsable: Data Administrator

El archivo mensual de BTS trae unas 110 columnas. Seleccionamos **56**, organizadas en las 8 categorías que pide el enunciado. La lista de columnas que usa el código está en [etl/columnas.py](../../etl/columnas.py) y debe coincidir con este documento.

**Criterios de selección:**
1. La columna responde a alguna pregunta de negocio (PN-01 a PN-12) o alimenta un KPI (K1–K10).
2. La columna es necesaria como clave del modelo estrella.
3. Se descartan columnas redundantes, como nombres que ya vienen en las lookup tables o códigos FIPS y WAC duplicados.
4. Se descarta el detalle de los desvíos 2 a 5, que casi siempre está vacío. El desvío 1 se conserva.

## Columnas seleccionadas

### 1. Time Period
| Columna | Tipo | Uso / justificación |
|---|---|---|
| `Year`, `Quarter`, `Month`, `DayofMonth`, `DayOfWeek` | int | Estacionalidad (O2) y `dim_fecha` |
| `FlightDate` | date | Clave de fecha y `fecha_id` |

### 2. Airline
| Columna | Tipo | Uso / justificación |
|---|---|---|
| `Reporting_Airline` | str | Código único de aerolínea. Clave hacia `L_UNIQUE_CARRIERS` (O3) |
| `DOT_ID_Reporting_Airline` | int | Identificador estable de la aerolínea a lo largo de los años |
| `Tail_Number` | str | Matrícula del avión, para rastrear retrasos en cadena (`LateAircraftDelay`) |
| `Flight_Number_Reporting_Airline` | int | Número de vuelo. Forma parte de la clave natural del vuelo |

### 3. Origin and Destination
| Columna | Tipo | Uso / justificación |
|---|---|---|
| `OriginAirportID`, `DestAirportID` | int | ID estable del aeropuerto. Clave hacia `L_AIRPORT_ID` y `dim_airport` |
| `Origin`, `Dest` | str | Código IATA, para unir con coordenadas y clima |
| `OriginCityName`, `DestCityName` | str | Etiquetas del dashboard |
| `OriginState`, `DestState` | str | Análisis geográfico por región (O4) |

### 4. Departure Performance
| Columna | Tipo | Uso / justificación |
|---|---|---|
| `CRSDepTime` | hhmm | Hora de salida programada (local) |
| `DepTime` | hhmm | Hora de salida real. Sirve para comparar lo programado con lo real |
| `DepDelay`, `DepDelayMinutes` | float | Retraso de salida (`retraso_salida` en la tabla de hechos) |
| `DepDel15` | 0/1 | Indicador de salida retrasada (K2) |
| `DepTimeBlk` | str | Franja horaria (O2) |
| `TaxiOut`, `WheelsOff` | float / hhmm | Congestión en el aeropuerto de origen (K10) |

### 5. Arrival Performance
| Columna | Tipo | Uso / justificación |
|---|---|---|
| `CRSArrTime`, `ArrTime` | hhmm | Hora de llegada programada y real |
| `ArrDelay`, `ArrDelayMinutes` | float | Retraso de llegada (`retraso_llegada` en la tabla de hechos) |
| `ArrDel15` | 0/1 | **Variable objetivo del modelo** (O6) y base del OTP (K1) |
| `ArrTimeBlk` | str | Franja horaria de llegada |
| `TaxiIn`, `WheelsOn` | float / hhmm | Congestión en el aeropuerto de destino |

### 6. Cancellations and Diversions
| Columna | Tipo | Uso / justificación |
|---|---|---|
| `Cancelled` | 0/1 | Tasa de cancelación (K3) y `estado_vuelo` |
| `CancellationCode` | A/B/C/D | Motivo: A = aerolínea, B = clima, C = NAS, D = seguridad. Clave hacia `L_CANCELLATION` |
| `Diverted` | 0/1 | Tasa de desvío (K4) y `estado_vuelo` |
| `DivAirportLandings`, `DivReachedDest`, `DivArrDelay`, `DivDistance` | num | Resultado del desvío |
| `Div1Airport` | str | Primer aeropuerto alterno |

### 7. Flight Summaries
| Columna | Tipo | Uso / justificación |
|---|---|---|
| `CRSElapsedTime`, `ActualElapsedTime`, `AirTime` | float | Duración programada vs. real (K8, dashboard #4) |
| `Flights` | int | Conteo de vuelos (siempre 1) |
| `Distance`, `DistanceGroup` | float / int | `distancia` en la tabla de hechos y segmentación por distancia |

### 8. Cause of Delay (informado solo cuando el retraso es de 15 minutos o más)
| Columna | Tipo | Uso / justificación |
|---|---|---|
| `CarrierDelay` | float | Minutos atribuibles a la aerolínea |
| `WeatherDelay` | float | Minutos por clima extremo (O4) |
| `NASDelay` | float | Minutos atribuibles al sistema nacional de aviación (tráfico, clima no extremo) |
| `SecurityDelay` | float | Minutos por seguridad |
| `LateAircraftDelay` | float | Minutos por llegada tardía del avión anterior |

### 9. Gate Return Information at Origin Airport
| Columna | Tipo | Uso / justificación |
|---|---|---|
| `FirstDepTime` | hhmm | Primera salida de puerta cuando el avión regresó a ella |
| `TotalAddGTime` | float | Tiempo total añadido por regresos a puerta |
| `LongestAddGTime` | float | Regreso a puerta más largo |

## Columnas descartadas (resumen)

| Columnas | Motivo |
|---|---|
| `IATA_CODE_Reporting_Airline` | Redundante con `Reporting_Airline` |
| `*AirportSeqID`, `*CityMarketID` | No las necesitamos; `AirportID` ya es estable |
| `*StateFips`, `*StateName`, `*Wac` | Redundantes con `State` o disponibles en las lookup tables |
| `DepartureDelayGroups`, `ArrivalDelayGroups` | Las recalculamos como `categoria_retraso` en la Fase 3, con nuestras propias reglas |
| `Div2*` a `Div5*` y el detalle de `Div1` (salvo `Div1Airport`) | Casi siempre vacías |

## Notas que hay que verificar en el EDA (para el informe de calidad)

- Las columnas de causa de retraso son nulas cuando `ArrDel15 = 0`. Ese nulo es **esperado**: significa "no aplica", no es un dato faltante.
- `DepTime` y `ArrTime` son nulas en los vuelos cancelados. También es un nulo esperado.
- Las horas vienen como `hhmm` en hora **local** del aeropuerto, y `2400` representa la medianoche. Hay que convertirlas en la Fase 3.
- Hay que comprobar si alguna columna cambió de nombre o de definición entre 2012 y 2022.
