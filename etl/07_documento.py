"""07 · Une docs/ en reports/CRISP-DM_Grupo4.pdf y dibuja el modelo estrella.

Uso: .venv/bin/python etl/07_documento.py
"""

import re

import markdown
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from xhtml2pdf import pisa

from comun import FIGURAS, RAIZ, REPORTES

TITULO = "Puntualidad aérea en EE. UU. — Documento CRISP-DM"
ORDEN = ["01_business_understanding/business_understanding.md", "01_business_understanding/canvas_kpis_requerimientos.md",
         "02_data_understanding/inventario_fuentes.md", "02_data_understanding/eda.md",
         "02_data_understanding/informe_calidad.md", "03_data_preparation/resumen_etl.md",
         "04_modelo_estrella/modelo_estrella.md", "05_evaluation/informe_evaluacion.md",
         "06_deployment/manual_tecnico.md", "02_data_understanding/diccionario_datos.md"]
CSS = """
@page { size: letter; margin: 1.7cm 2cm 1.8cm 2cm; @frame pie { -pdf-frame-content: pie; bottom: 0.8cm; left: 2cm; width: 17cm; height: 0.7cm; } }
@font-face { font-family: Doc; src: url(FUENTES/DejaVuSans.ttf); }
@font-face { font-family: Doc; font-weight: bold; src: url(FUENTES/DejaVuSans-Bold.ttf); }
body { font-family: Doc; font-size: 8.8pt; line-height: 1.25; } h1, h2, h3 { -pdf-keep-with-next: true; } h1 { font-size: 17pt; } h2 { font-size: 12.5pt; } h3 { font-size: 10.5pt; }
table { width: 100%; border: 0.5pt solid #c2c2c2; } th, td { border: 0.5pt solid #c2c2c2; padding: 2pt; font-size: 7.5pt; text-align: left; vertical-align: top; }
th { background-color: #efefef; } code { font-family: Doc; } pre { font-family: Doc; font-size: 8pt; background-color: #f4f4f4; padding: 4pt; }
img { width: 400pt; } .salto { page-break-before: always; }
""".replace("FUENTES", matplotlib.get_data_path() + "/fonts/ttf")


def diagrama():
    ddl = (RAIZ / "sql/ddl/01_modelo_estrella.sql").read_text(encoding="utf-8")
    tablas = {}
    for n, cuerpo in re.findall(r"dw\.(\w+) \(\n(.*?)\n\);", ddl, re.S):
        tablas[n] = [(m[1], m[2], "PK" if "PRIMARY KEY" in linea else "FK" if "REFERENCES" in linea else "")
                     for linea in cuerpo.splitlines() if (m := re.match(r"\s+([a-z_]+)\s+([A-Z]+)", linea))]
    pos = {"fact_flights": (4.1, 9.6), "dim_airline": (0, 9.6), "dim_airport": (0, 7.4), "dim_hora": (0, 3.6),
           "dim_fecha": (8.2, 9.6), "dim_estado": (8.2, 5.4), "dim_cancelacion": (8.2, 3.6)}
    fig, ax = plt.subplots(figsize=(11, 9))
    for d in pos:
        if d != "fact_flights":
            x, y = pos[d]
            ax.plot([x + 3 if x == 0 else x, 4.1 if x == 0 else 7.1], [y - 0.15] * 2, color="#666666", lw=1.2, zorder=0)
            ax.text(x + 3.05 if x == 0 else x - 0.05, y - 0.05, "1", ha="left" if x == 0 else "right", fontsize=9)
            ax.text(4.05 if x == 0 else 7.15, y - 0.05, "N", ha="right" if x == 0 else "left", fontsize=9)
    for n, (x, y) in pos.items():
        al = 0.3
        ax.add_patch(plt.Rectangle((x, y - al), 3, al, color="#1757ac" if n == "fact_flights" else "#257de0"))
        ax.text(x + 0.1, y - al / 2, n, color="white", weight="bold", va="center", fontsize=10)
        cols = tablas[n]
        ax.add_patch(plt.Rectangle((x, y - al - 0.25 * len(cols)), 3, 0.25 * len(cols), fc="white", ec="#c2c2c2"))
        for i, (c, t, k) in enumerate(cols):
            yy = y - al - 0.25 * (i + 0.5)
            ax.text(x + 0.1, yy, c, va="center", fontsize=8, weight="bold" if k else "normal")
            ax.text(x + 2.9, yy, f"{t.lower()} {k}", va="center", ha="right", fontsize=7, color="#666666")
    ax.text(0, 4.35, "dim_airport se usa dos veces:\norigen y destino", fontsize=8, color="#666666")
    ax.set(xlim=(-0.1, 11.3), ylim=(2, 9.8))
    ax.axis("off")
    fig.savefig(FIGURAS / "fase4_modelo_estrella.png", dpi=150, bbox_inches="tight", facecolor="white")


def main():
    diagrama()
    partes = [f"<h1>{TITULO}</h1><p>Grupo 4 · Análisis de Datos · Versión preliminar con datos de 2012</p>"]
    for i, ruta in enumerate(ORDEN):
        t = (RAIZ / "docs" / ruta).read_text(encoding="utf-8")
        t = re.sub(r"```mermaid.*?```", "", t, flags=re.S)
        t = t.replace("🔲", "[pendiente]").replace("✅ ", "")
        t = re.sub(r"(?<!!)\[([^\]]+)\]\((?!http)[^)]*\)", r"\1", t)  # enlaces locales
        t = t.replace("../../reports/figures", str(FIGURAS))
        t = re.sub(r"(?m)^(?![\s>*\-|#\d])(.+)\n(?=[-*] )", r"\1\n\n", t)
        partes.append(f'<div class="{"" if i == 0 else "salto"}">' + markdown.markdown(t, extensions=["tables", "fenced_code"]) + "</div>")
    html = f'<html><head><meta charset="utf-8"><style>{CSS}</style></head><body>{"".join(partes)}<div id="pie">Grupo 4 · Análisis de Datos</div></body></html>'
    with open(REPORTES / "CRISP-DM_Grupo4.pdf", "wb") as f:
        if pisa.CreatePDF(html, dest=f, encoding="utf-8").err:
            raise SystemExit("No se pudo crear el PDF")


if __name__ == "__main__":
    main()
