"""06 · Genera dashboard/dashboard.html (prototipo interactivo, un solo archivo sin servidor).

Parte de dashboard/datos/agg_dashboard.csv, que crea 04_cargar_estrella.py.
Uso: .venv/bin/python etl/06_dashboard.py
"""

import json

import pandas as pd

from comun import RAIZ, TABLERO

M = ["vuelos", "puntuales", "completados", "cancelados", "desviados", "leves", "moderados", "severos", "min_retraso",
     "min_programados", "min_reales", "min_aerolinea", "min_avion_previo", "min_nas", "min_clima", "min_seguridad"]


def main():
    d = pd.read_csv(TABLERO / "agg_dashboard.csv", parse_dates=["fecha"])
    d["mes"] = d.fecha.dt.strftime("%Y-%m")
    g = d.groupby(["mes", "aerolinea", "aeropuerto_cod"])[M].sum().reset_index()
    if (g[M].sum() != d[M].sum()).any():
        raise SystemExit("Los totales no cuadran")
    meses, aers = sorted(g.mes.unique()), sorted(g.aerolinea.unique())
    ap = d.drop_duplicates("aeropuerto_cod").sort_values("aeropuerto_cod")
    im, ia = {k: i for i, k in enumerate(meses)}, {k: i for i, k in enumerate(aers)}
    ip = {k: i for i, k in enumerate(ap.aeropuerto_cod)}
    filas = [[im[r[0]], ia[r[1]], ip[r[2]], *map(int, r[3:])] for r in g.itertuples(index=False)]
    datos = {"meses": meses, "aerolineas": aers, "medidas": M, "filas": filas,
             "aeropuertos": ap[["aeropuerto_cod", "ciudad", "latitud", "longitud"]].round(3).values.tolist(),
             "rango": f"{d.fecha.min():%d/%m/%Y} – {d.fecha.max():%d/%m/%Y}"}
    html = (RAIZ / "dashboard/plantilla.html").read_text(encoding="utf-8")
    js = json.dumps(datos, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    (RAIZ / "dashboard/dashboard.html").write_text(html.replace("/*DATOS*/null", js), encoding="utf-8")
    print(f"{len(filas):,} filas; {len(js) / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
