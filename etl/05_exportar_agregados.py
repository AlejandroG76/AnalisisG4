"""05 · Exporta las vistas materializadas del dashboard a CSV (F6 · puente a
Looker Studio).

Looker Studio no se conecta a un PostgreSQL local de Docker: el plan del grupo
usa Google Sheets como puente. Este script genera los 3 CSV listos para
importar a Google Sheets (Archivo > Importar):
  - data/processed/agg_dash_aeropuerto_mes.csv      (mes + aerolínea + aeropuerto)
  - data/processed/agg_dash_patron_horario.csv       (mes + día + franja + aerolínea)
  - data/processed/agg_dash_clima_diario.csv         (día + aeropuerto + clima · RA-07)

Prerrequisito: etl/04_cargar_postgres.py ya ejecutado (y etl/06_cargar_clima.py
para que la vista de clima no salga vacía).
Uso:  python etl/05_exportar_agregados.py
"""

import os
import sys
from pathlib import Path

try:
    import psycopg2
except ImportError:
    sys.exit("Falta psycopg2-binary: pip install psycopg2-binary")

RAIZ = Path(__file__).resolve().parent.parent
SALIDA = RAIZ / "data" / "processed"

CONN = dict(
    host=os.environ.get("PGHOST", "localhost"),
    port=int(os.environ.get("PGPORT") or "5432"),
    dbname=os.environ.get("PGDATABASE", "grupo4"),
    user=os.environ.get("PGUSER", "grupo4"),
    password=os.environ.get("PGPASSWORD", "grupo4"),
)

VISTAS = ["agg_dash_aeropuerto_mes", "agg_dash_patron_horario", "agg_dash_clima_diario"]


def main():
    SALIDA.mkdir(parents=True, exist_ok=True)
    conn = psycopg2.connect(**CONN)
    try:
        with conn.cursor() as cur:
            for vista in VISTAS:
                destino = SALIDA / f"{vista}.csv"
                with open(destino, "w", encoding="utf-8") as f:
                    cur.copy_expert(
                        f"COPY (SELECT * FROM {vista}) TO STDOUT "
                        "WITH (FORMAT csv, HEADER true)", f
                    )
                print(f"✓ {vista}: {destino.name} "
                      f"({sum(1 for _ in open(destino, encoding='utf-8')) - 1:,} filas)")
    finally:
        conn.close()
    print("\nSiguiente: importar los CSV a Google Sheets y conectar Looker Studio "
          "desde ahí (lo coordina el BI Analyst).")


if __name__ == "__main__":
    main()
