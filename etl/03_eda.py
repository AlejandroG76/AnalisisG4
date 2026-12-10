"""03 · Análisis exploratorio (Fase 2): figuras, métricas y diccionario de datos.

Crea  reports/figures/fase2_*.png, reports/eda_metricas.json, reports/perfil_columnas.csv
      docs/02_data_understanding/diccionario_datos.md
Uso: .venv/bin/python etl/03_eda.py
"""

import json
import re

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap
from scipy.stats import chi2_contingency

from comun import AEROLINEAS, FIGURAS, LIMPIO, RAIZ, REGION_POR_ESTADO, REPORTES, VERSION, meses_disponibles

AZUL, GRIS, TINTA, TINTA2 = "#257de0", "#c2c2c2", "#191919", "#666666"
CATEG = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"]
SECUENCIAL = LinearSegmentedColormap.from_list("azul", ["#cce3fd", "#84b9f3", "#338ced", "#1b64be", "#0e3d7e"])
CAUSAS = ["CarrierDelay", "LateAircraftDelay", "NASDelay", "WeatherDelay", "SecurityDelay"]
NOM_CAUSA = ["Aerolínea", "Avión anterior tarde", "Sistema aéreo (NAS)", "Clima extremo", "Seguridad"]
MESES = "Ene Feb Mar Abr May Jun Jul Ago Sep Oct Nov Dic".split()
DIAS = "Lun Mar Mié Jue Vie Sáb Dom".split()
plt.rcParams.update({
    "font.size": 10, "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": GRIS,
    "axes.labelcolor": TINTA2, "xtick.color": TINTA2, "ytick.color": TINTA2, "text.color": TINTA,
    "axes.titlelocation": "left", "axes.titleweight": "bold", "axes.titlesize": 12, "figure.dpi": 150,
})

DERIVADAS = {
    "flight_id": "Identificador único del vuelo (AAAAMM + orden dentro del mes)",
    "fecha_id": "Clave de fecha AAAAMMDD", "semana": "Semana ISO", "trimestre": "Trimestre del año",
    "es_festivo": "Verdadero si la fecha es festivo federal de EE. UU.",
    "hora_salida": "Hora local programada de salida (0-23)",
    "franja_horaria": "Madrugada 0-5, Mañana 6-11, Tarde 12-17, Noche 18-23",
    "estado_vuelo": "Completado, Cancelado o Desviado",
    "retraso_total": "Minutos de llegada tarde; los adelantos cuentan 0",
    "categoria_retraso": "A tiempo (<15), Leve (15-44), Moderado (45-119), Severo (120+), Sin llegada regular",
    "salida_prog_utc": "Salida programada en UTC", "llegada_prog_utc": "Llegada programada en UTC",
    "salida_real_utc": "Salida real en UTC", "llegada_real_utc": "Llegada real en UTC",
}


def tasa(g):
    """K1 oficial del DOT: puntuales / programados (cancelados y desviados cuentan como no puntuales)."""
    r = g.agg(vuelos=("Cancelled", "size"), puntuales=("puntual", "sum"), tarde=("tarde", "sum"),
              completados=("completado", "sum"), cancelados=("Cancelled", "sum"), retraso=("retraso_total", "mean"))
    r["otp"] = r.puntuales / r.vuelos * 100
    r["pct_tarde"] = r.tarde / r.completados * 100
    r["pct_cancel"] = r.cancelados / r.vuelos * 100
    return r


def guardar(fig, nombre):
    fig.tight_layout()
    fig.savefig(FIGURAS / f"fase2_{nombre}.png", bbox_inches="tight", facecolor="white")
    plt.close(fig)


def barras_h(serie, titulo, xlabel, nombre, fmt="{:.1f}%"):
    s = serie.iloc[::-1]
    fig, ax = plt.subplots(figsize=(7, 0.34 * len(s) + 1.2))
    ax.barh(s.index, s.values, color=AZUL, height=0.65)
    for i, v in enumerate(s.values):
        ax.text(v, i, " " + fmt.format(v), va="center", fontsize=9)
    ax.set(title=titulo, xlabel=xlabel, xlim=(0, s.max() * 1.13))
    ax.tick_params(axis="y", length=0)
    guardar(fig, nombre)


def diccionario(perfil, tipos, filas, rango):
    md = (RAIZ / "docs/02_data_understanding/seleccion_columnas.md").read_text(encoding="utf-8")
    texto = {}
    for linea in md.split("## Columnas descartadas")[0].splitlines():
        m = re.match(r"\| (`.+?`(?:, `.+?`)*) \| .+? \| (.+) \|$", linea)
        if m:
            for c in re.findall(r"`(\w+)`", m.group(1)):
                texto[c] = m.group(2)
    texto.update(DERIVADAS)
    out = [f"# Diccionario de datos — flights_clean_{VERSION}", "",
           f"Generado por `etl/03_eda.py`; no editar a mano. **Cobertura:** {rango} · **Filas:** {filas:,} · "
           "**Granularidad:** 1 fila = 1 vuelo programado · **Clave:** `flight_id`", "",
           "Las horas `hhmm` están en hora local del aeropuerto. La justificación completa de cada campo está en "
           "[seleccion_columnas.md](seleccion_columnas.md).", "",
           "| Campo | Origen | Tipo | % nulos | Descripción y uso |", "|---|---|---|---|---|"]
    for c, p in perfil.items():
        out.append(f"| `{c}` | {'Derivado' if c in DERIVADAS else 'BTS'} | {tipos[c]} | {p:.2f} | {texto.get(c, '')} |")
    faltan = [c for c in perfil.index if c not in texto]
    if faltan:
        raise SystemExit(f"Sin descripción: {faltan}")
    (RAIZ / "docs/02_data_understanding/diccionario_datos.md").write_text("\n".join(out) + "\n", encoding="utf-8")


def main():
    FIGURAS.mkdir(parents=True, exist_ok=True)
    rutas = meses_disponibles(LIMPIO)
    nulos, filas, tipos = 0, 0, None
    for r in rutas:  # perfil mes a mes para no agotar la memoria
        d = pd.read_parquet(r)
        nulos, filas, tipos = nulos + d.isna().sum(), filas + len(d), d.dtypes.astype(str)
    perfil = nulos / filas * 100
    perfil.rename("pct_nulos").to_csv(REPORTES / "perfil_columnas.csv")

    cols = ["FlightDate", "Year", "Month", "DayOfWeek", "Reporting_Airline", "Origin", "OriginCityName", "Dest",
            "DestCityName", "DestState", "CRSElapsedTime", "ActualElapsedTime", "Distance", "DepDelay", "ArrDelay",
            "ArrDel15", "TaxiOut", "TaxiIn", "AirTime", "Cancelled", "CancellationCode", "Diverted", "hora_salida",
            "es_festivo", "estado_vuelo", "retraso_total", "categoria_retraso", *CAUSAS]
    d = pd.concat([pd.read_parquet(r, columns=cols).astype(
        {c: "category" for c in ["Reporting_Airline", "Origin", "OriginCityName", "Dest", "DestCityName", "DestState",
                                  "CancellationCode", "estado_vuelo", "categoria_retraso"]}) for r in rutas])
    for c in d.select_dtypes("object"):
        d[c] = d[c].astype("category")
    d["completado"] = d["estado_vuelo"].eq("Completado")
    d["tarde"] = d["ArrDel15"].eq(1)
    d["puntual"] = d["ArrDel15"].eq(0)
    rango = f"{d.FlightDate.min():%Y-%m-%d} a {d.FlightDate.max():%Y-%m-%d}"
    diccionario(perfil, tipos, filas, rango)
    comp = d[d.completado]
    M = {"cobertura": rango, "filas": filas, "aeropuertos": int(d.Origin.nunique())}

    g = tasa(d.assign(t=0).groupby("t")).iloc[0]
    M["global"] = {**g.round(3).to_dict(), "otp_completados": round(float(comp.puntual.mean() * 100), 3),
                   "desviados": int(d.Diverted.sum()),
                   "retraso_medio_de_retrasados": round(float(comp.loc[comp.tarde, "ArrDelay"].mean()), 2)}
    M["categorias_pct"] = (d.categoria_retraso.value_counts(normalize=True) * 100).round(2).to_dict()
    M["percentiles_llegada"] = {str(q): float(comp.ArrDelay.quantile(q)) for q in [0, .01, .25, .5, .75, .9, .95, .99, 1]}
    q1, q3 = comp.ArrDelay.quantile([.25, .75])
    M["outliers_IQR"] = {"limite_sup": float(q3 + 1.5 * (q3 - q1)), "limite_inf": float(q1 - 1.5 * (q3 - q1)),
                         "pct_sup": round(float((comp.ArrDelay > q3 + 1.5 * (q3 - q1)).mean() * 100), 2),
                         "pct_inf": round(float((comp.ArrDelay < q1 - 1.5 * (q3 - q1)).mean() * 100), 2)}

    # Distribución
    fig, ax = plt.subplots(figsize=(7, 3.4))
    ax.hist(comp.ArrDelay.clip(-60, 180), bins=np.arange(-60, 181, 5), color=AZUL, rwidth=0.88)
    ax.axvline(15, color=TINTA, lw=1, ls="--")
    ax.text(17, ax.get_ylim()[1] * 0.93, "15 min: umbral de retraso", fontsize=9)
    ax.yaxis.set_major_formatter(lambda v, _: f"{v / 1000:.0f} mil")
    ax.set(title="Distribución del retraso de llegada", xlabel="Minutos (valores fuera de −60 a 180 agrupados en los extremos)", ylabel="Vuelos")
    guardar(fig, "distribucion_retrasos")

    # Estacionalidad
    mes = tasa(d.groupby("Month"))
    M["mes"] = mes.round(2).to_dict("index")
    fig, ax = plt.subplots(figsize=(7, 3.2))
    ax.plot(mes.index, mes.otp, color=AZUL, lw=2, marker="o", ms=6)
    for m_ in {mes.otp.idxmin(), mes.otp.idxmax(), mes.index[-1]}:
        ax.annotate(f"{mes.otp[m_]:.1f}%", (m_, mes.otp[m_]), xytext=(0, 8), textcoords="offset points", ha="center")
    ax.set_xticks(mes.index, [MESES[i - 1] for i in mes.index])
    ax.set(title="Puntualidad por mes", ylabel="% puntual sobre programados", ylim=(mes.otp.min() - 3, mes.otp.max() + 4))
    ax.grid(axis="y", color="#e7e7e7", lw=0.6)
    guardar(fig, "puntualidad_mes")
    M["dia_semana"] = tasa(d.groupby("DayOfWeek")).round(2).to_dict("index")
    M["hora"] = tasa(d.groupby("hora_salida")).round(2).to_dict("index")
    piv = comp.pivot_table(index="DayOfWeek", columns="hora_salida", values="tarde", aggfunc=["mean", "size"])
    calor = (piv["mean"] * 100).where(piv["size"] >= 500)
    calor = calor.dropna(axis=1, how="all")
    fig, ax = plt.subplots(figsize=(8.5, 3.2))
    im = ax.imshow(calor, aspect="auto", cmap=SECUENCIAL)
    ax.set_xticks(range(calor.shape[1]), calor.columns)
    ax.set_yticks(range(len(calor)), [DIAS[i - 1] for i in calor.index])
    ax.set(title="% de vuelos retrasados por día y hora programada de salida", xlabel="Hora local de salida")
    ax.tick_params(length=0)
    for s in ax.spines.values():
        s.set_visible(False)
    fig.colorbar(im, ax=ax, label="% retrasados")
    guardar(fig, "calor_dia_hora")

    # Festivos y periodos de viaje
    f = d.FlightDate
    jue = {a: pd.date_range(f"{a}-11-01", f"{a}-11-30", freq="W-THU")[3] for a in f.dt.year.unique()}
    accion = f.dt.year.map(jue)
    per = np.select([(f >= accion - pd.Timedelta(days=1)) & (f <= accion + pd.Timedelta(days=3)),
                     ((f.dt.month == 12) & (f.dt.day >= 20)) | ((f.dt.month == 1) & (f.dt.day <= 3)),
                     (f.dt.month == 7) & f.dt.day.between(3, 5)],
                    ["Acción de Gracias", "Navidad y Año Nuevo", "4 de julio"], "Resto del año")
    M["periodos"] = tasa(d.groupby(per)).round(2).to_dict("index")
    M["festivo_federal"] = {str(k): v for k, v in tasa(d.groupby("es_festivo")).round(2).to_dict("index").items()}

    # Pruebas de significancia (con tantos vuelos, importa el tamaño del efecto: V de Cramér)
    M["chi2"] = {}
    for c in ["Month", "DayOfWeek", "hora_salida", "Reporting_Airline"]:
        t = pd.crosstab(comp[c], comp.tarde)
        x, p, gl, _ = chi2_contingency(t)
        M["chi2"][c] = {"chi2": round(x), "gl": int(gl), "p": float(p), "V": round(float(np.sqrt(x / t.values.sum())), 4)}

    # Aerolíneas
    al = tasa(d.groupby("Reporting_Airline", observed=True)).sort_values("otp", ascending=False)
    M["aerolinea"] = al.round(2).to_dict("index")
    barras_h(al.otp.rename(index=AEROLINEAS), "Puntualidad por aerolínea", "% puntual sobre programados", "ranking_aerolineas")

    # Aeropuertos de llegada con al menos 10 000 vuelos/año de media
    umbral = 10_000 * d.Year.nunique()
    ap = tasa(d.groupby("Dest", observed=True))
    ap = ap[ap.vuelos >= umbral].sort_values("pct_tarde", ascending=False)
    M["aeropuerto_umbral_vuelos"], M["aeropuertos_comparados"] = umbral, len(ap)
    top = ap.head(10)
    causa_top = comp[comp.tarde & comp.Dest.isin(top.index)].groupby("Dest", observed=True)[CAUSAS].sum()
    causa_top = causa_top.div(causa_top.sum(axis=1), axis=0) * 100
    M["aeropuerto_top10"] = top.round(2).join(causa_top.round(1)).to_dict("index")
    M["aeropuerto_mejores5"] = ap.tail(5).round(2).to_dict("index")
    M["top10_cuota_retrasos"] = round(float(top.tarde.sum() / d.tarde.sum() * 100), 2)
    ciudades = d.drop_duplicates("Dest").set_index("Dest").DestCityName.astype(str)
    barras_h(top.pct_tarde.rename(index=lambda c: f"{c} · {ciudades[c].split(',')[0]}"),
             "10 aeropuertos con más llegadas retrasadas", "% de llegadas con 15+ min de retraso", "top10_aeropuertos")

    # Causas
    tot = comp[CAUSAS].sum()
    M["causas_pct"] = (tot / tot.sum() * 100).round(2).to_dict()
    ca = comp.groupby("Reporting_Airline", observed=True)[CAUSAS].sum()
    ca = ca.div(ca.sum(axis=1), axis=0) * 100
    M["causas_aerolinea"] = ca.round(1).to_dict("index")
    o = ca.loc[al.index[::-1]]
    fig, ax = plt.subplots(figsize=(8, 5.4))
    izq = np.zeros(len(o))
    for c, n, color in zip(CAUSAS, NOM_CAUSA, CATEG):
        ax.barh([AEROLINEAS.get(i, i) for i in o.index], o[c], left=izq, color=color, label=n, height=0.7, edgecolor="white", lw=1)
        for i, v in enumerate(o[c]):
            if v >= 8:
                ax.text(izq[i] + v / 2, i, f"{v:.0f}", ha="center", va="center", fontsize=8, color=TINTA)
        izq += o[c].values
    ax.set(title="Causas del retraso por aerolínea", xlabel="% de los minutos de retraso", xlim=(0, 100))
    ax.title.set_position((0, 1.1))
    ax.legend(ncol=3, loc="upper center", bbox_to_anchor=(0.45, -0.1), frameon=False, fontsize=9)
    guardar(fig, "causas_aerolinea")
    comp = comp.assign(region=comp.DestState.astype(str).map(REGION_POR_ESTADO).fillna("Territorios"))
    cr = comp.groupby("region")[CAUSAS].sum()
    M["causas_region"] = cr.div(cr.sum(axis=1), axis=0).mul(100).round(1).to_dict("index")
    cm = comp.groupby("Month")[CAUSAS].sum()
    M["clima_pct_por_mes"] = cm.WeatherDelay.div(cm.sum(axis=1)).mul(100).round(2).to_dict()
    M["cancelacion_motivo"] = d.CancellationCode.value_counts().to_dict()
    M["cancel_clima_por_mes"] = d[d.CancellationCode.eq("B")].groupby("Month").size().to_dict()
    dia = tasa(d.groupby("FlightDate"))
    M["dias_mas_cancelados"] = {f"{k:%Y-%m-%d}": round(v, 2) for k, v in dia.pct_cancel.nlargest(5).items()}
    M["dias_menos_puntuales"] = {f"{k:%Y-%m-%d}": round(v, 2) for k, v in dia.otp.nsmallest(5).items()}

    # Programado vs. real y correlaciones
    comp["recuperado"] = comp.DepDelay - comp.ArrDelay
    comp["dist"] = pd.cut(comp.Distance, [0, 500, 1000, 1500, 2500, 6000], labels=["<500", "500-1000", "1000-1500", "1500-2500", ">2500"])
    M["duracion"] = {"prog": round(float(comp.CRSElapsedTime.mean()), 2), "real": round(float(comp.ActualElapsedTime.mean()), 2)}
    M["recuperado_por_distancia"] = comp.groupby("dist", observed=True).recuperado.mean().round(2).to_dict()
    v = ["DepDelay", "ArrDelay", "TaxiOut", "TaxiIn", "AirTime", "Distance", "hora_salida"]
    cor = comp[v].sample(min(500_000, len(comp)), random_state=42).corr("spearman")
    M["spearman"] = cor.round(3).to_dict()
    M["pearson_dep_arr"] = round(float(comp.DepDelay.corr(comp.ArrDelay)), 3)
    etiq = ["Retraso salida", "Retraso llegada", "Taxi salida", "Taxi llegada", "Tiempo en aire", "Distancia", "Hora salida"]
    fig, ax = plt.subplots(figsize=(6.4, 5.2))
    div = LinearSegmentedColormap.from_list("d", ["#ec4647", "#efefef", "#257de0"])
    ax.imshow(cor, cmap=div, vmin=-1, vmax=1)
    for i in range(len(v)):
        for j in range(len(v)):
            ax.text(j, i, f"{cor.iloc[i, j]:.2f}", ha="center", va="center", fontsize=9)
    ax.set_xticks(range(len(v)), etiq, rotation=35, ha="right")
    ax.set_yticks(range(len(v)), etiq)
    ax.set_title("Correlación de Spearman")
    ax.tick_params(length=0)
    for s in ax.spines.values():
        s.set_visible(False)
    guardar(fig, "correlacion")

    (REPORTES / "eda_metricas.json").write_text(json.dumps(M, indent=1, ensure_ascii=False, default=float), encoding="utf-8")


if __name__ == "__main__":
    main()
