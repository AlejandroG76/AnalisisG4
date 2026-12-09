"""Columnas seleccionadas del dataset BTS On-Time Performance.

Fuente de verdad documentada en docs/02_data_understanding/seleccion_columnas.md.
Si cambias esta lista, actualiza también ese documento (regla de gobierno de datos).
"""

COLUMNAS = {
    "time_period": ["Year", "Quarter", "Month", "DayofMonth", "DayOfWeek", "FlightDate"],
    "airline": [
        "Reporting_Airline",
        "DOT_ID_Reporting_Airline",
        "Tail_Number",
        "Flight_Number_Reporting_Airline",
    ],
    "origin_destination": [
        "OriginAirportID", "Origin", "OriginCityName", "OriginState",
        "DestAirportID", "Dest", "DestCityName", "DestState",
    ],
    "departure_performance": [
        "CRSDepTime", "DepTime", "DepDelay", "DepDelayMinutes", "DepDel15",
        "DepTimeBlk", "TaxiOut", "WheelsOff",
    ],
    "arrival_performance": [
        "WheelsOn", "TaxiIn", "CRSArrTime", "ArrTime", "ArrDelay",
        "ArrDelayMinutes", "ArrDel15", "ArrTimeBlk",
    ],
    "cancellations_diversions": [
        "Cancelled", "CancellationCode", "Diverted",
        "DivAirportLandings", "DivReachedDest", "DivArrDelay", "DivDistance", "Div1Airport",
    ],
    "flight_summaries": [
        "CRSElapsedTime", "ActualElapsedTime", "AirTime", "Flights", "Distance", "DistanceGroup",
    ],
    "cause_of_delay": [
        "CarrierDelay", "WeatherDelay", "NASDelay", "SecurityDelay", "LateAircraftDelay",
    ],
    "gate_return": ["FirstDepTime", "TotalAddGTime", "LongestAddGTime"],
}

COLUMNAS_SELECCIONADAS = [c for grupo in COLUMNAS.values() for c in grupo]

# Tipos para leer el CSV sin que pandas adivine mal (las horas hhmm se leen como texto
# para no perder ceros a la izquierda; se convierten en la Fase 3).
DTYPES = {
    "Reporting_Airline": "string",
    "Tail_Number": "string",
    "Origin": "string",
    "Dest": "string",
    "OriginCityName": "string",
    "DestCityName": "string",
    "OriginState": "string",
    "DestState": "string",
    "CancellationCode": "string",
    "Div1Airport": "string",
    "DepTimeBlk": "string",
    "ArrTimeBlk": "string",
    "CRSDepTime": "string",
    "DepTime": "string",
    "WheelsOff": "string",
    "WheelsOn": "string",
    "CRSArrTime": "string",
    "ArrTime": "string",
    "FirstDepTime": "string",
}
