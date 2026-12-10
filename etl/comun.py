"""Rutas, versión y catálogos compartidos por todos los scripts del proyecto."""

from pathlib import Path

import airportsdata

RAIZ = Path(__file__).resolve().parent.parent
MENSUAL = RAIZ / "data" / "interim" / "bts_mensual"
VERSION = "v0.1"  # v0.x = cobertura parcial; v1.0 cuando estén los 11 años
LIMPIO = RAIZ / "data" / "processed" / f"flights_clean_{VERSION}"
TABLERO = RAIZ / "dashboard" / "datos"
FIGURAS = RAIZ / "reports" / "figures"
REPORTES = RAIZ / "reports"

# Provisional: reemplazar por L_UNIQUE_CARRIERS cuando vuelva TranStats.
AEROLINEAS = {
    "9E": "Pinnacle / Endeavor Air", "AA": "American Airlines", "AS": "Alaska Airlines",
    "B6": "JetBlue Airways", "DL": "Delta Air Lines", "EV": "ExpressJet", "F9": "Frontier Airlines",
    "FL": "AirTran Airways", "G4": "Allegiant Air", "HA": "Hawaiian Airlines", "MQ": "American Eagle / Envoy Air",
    "NK": "Spirit Airlines", "OH": "PSA Airlines", "OO": "SkyWest Airlines", "QX": "Horizon Air",
    "UA": "United Airlines", "US": "US Airways", "VX": "Virgin America", "WN": "Southwest Airlines",
    "YV": "Mesa Airlines", "YX": "Republic Airways",
}

# Coordenadas y zona horaria por código IATA (paquete abierto airportsdata).
AEROPUERTOS = airportsdata.load("IATA")
# Cerrado en 2019: no figura en el catálogo actual.
AEROPUERTOS["ISN"] = {
    "name": "Sloulin Field International Airport (Williston)",
    "lat": 48.1779, "lon": -103.6424, "tz": "America/Chicago",
}

# Regiones del Censo de EE. UU. (los territorios van aparte).
REGIONES = {
    "Noreste": "CT ME MA NH RI VT NJ NY PA",
    "Medio Oeste": "IL IN MI OH WI IA KS MN MO NE ND SD",
    "Sur": "DE FL GA MD NC SC VA DC WV AL KY MS TN AR LA OK TX",
    "Oeste": "AZ CO ID MT NV NM UT WY AK CA HI OR WA",
}
REGION_POR_ESTADO = {e: r for r, estados in REGIONES.items() for e in estados.split()}


def meses_disponibles(carpeta):
    return sorted(carpeta.glob("On_Time_*.parquet"))
