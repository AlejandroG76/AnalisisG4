"""05 · Predicción de llegadas con 15+ min de retraso (Fase 5): 3 modelos y 2 referencias.

Partición temporal. Con un solo año: entrena ene-ago, valida sep-oct, prueba nov-dic.
Con 2012-2022: entrena 2012-2018, valida 2019, prueba 2022 (cambia solo, según los datos que haya).
Solo usa datos conocidos antes de salir. El umbral se elige en validación; prueba se mira una vez.

Crea reports/modelos_metricas.json, reports/figures/fase5_*.png, models/*.joblib
Uso: .venv/bin/python etl/05_modelos.py
"""

import json

import joblib
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, confusion_matrix, precision_recall_curve, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from comun import FIGURAS, LIMPIO, RAIZ, REPORTES, meses_disponibles

MUESTRA, SEMILLA = 800_000, 42
GRUPOS = {
    "h_aerolinea": ["Reporting_Airline"], "h_origen_hora": ["Origin", "hora_salida"],
    "h_destino_hora": ["Dest", "hora_salida"], "h_aerolinea_origen": ["Reporting_Airline", "Origin"],
    "h_ruta": ["Origin", "Dest"],
}
NUM = ["DayOfWeek", "hora_salida", "Distance", "CRSElapsedTime", "es_festivo"]
VARS = NUM + list(GRUPOS)
NOMBRES = {"DayOfWeek": "Día de la semana", "hora_salida": "Hora de salida", "Distance": "Distancia",
           "CRSElapsedTime": "Duración programada", "es_festivo": "Festivo", "h_aerolinea": "Historial aerolínea",
           "h_origen_hora": "Historial origen × hora", "h_destino_hora": "Historial destino × hora",
           "h_aerolinea_origen": "Historial aerolínea × origen", "h_ruta": "Historial ruta"}


def cargar():
    cols = ["FlightDate", "Reporting_Airline", "Origin", "Dest", "franja_horaria", "estado_vuelo", "ArrDel15", *NUM]
    partes = []
    for r in meses_disponibles(LIMPIO):
        d = pd.read_parquet(r, columns=cols)
        d = d[d.estado_vuelo.eq("Completado")].drop(columns="estado_vuelo")
        partes.append(d)
    d = pd.concat(partes, ignore_index=True)
    d["y"] = d.ArrDel15.astype("int8")
    d[NUM] = d[NUM].astype("float32")
    for c in ["Reporting_Airline", "Origin", "Dest", "franja_horaria"]:
        d[c] = d[c].astype("category")
    return d.dropna(subset=["CRSElapsedTime"])


def partir(d):
    a, m = d.FlightDate.dt.year, d.FlightDate.dt.month
    if a.nunique() > 1 and a.max() == 2022:
        return (d[a <= 2018], d[a == 2019], d[a == 2022]), "2012-2018 / 2019 / 2022"
    if a.nunique() == 1:
        return (d[m <= 8], d[m.isin([9, 10])], d[m >= 11]), f"{a.iloc[0]}: ene-ago / sep-oct / nov-dic"
    raise SystemExit("Define la partición para esta combinación de años.")


def suavizada(y, n, media, k=100):
    """Tasa histórica; los grupos con pocos vuelos se acercan a la media."""
    return (y + k * media) / (n + k)


def historial(train, otros):
    """Tasas aprendidas solo en entrenamiento.

    Dentro del entrenamiento, el historial de cada mes sale de los OTROS meses. Excluir solo el
    propio vuelo no basta: el valor delata la etiqueta y los árboles la memorizan.
    """
    media = train.y.mean()
    t = train.copy()
    sal = [o.copy() for o in otros]
    periodo = (t.FlightDate.dt.year * 100 + t.FlightDate.dt.month).rename("periodo")
    for nombre, g in GRUPOS.items():
        total = train.groupby(g, observed=True).y.agg(["sum", "size"])
        mes = train.assign(periodo=periodo).groupby([*g, "periodo"], observed=True).y.agg(["sum", "size"]).reset_index()
        mes = mes.merge(total.reset_index(), on=g, suffixes=("_m", "_t"))
        mes[nombre] = suavizada(mes.sum_t - mes.sum_m, mes.size_t - mes.size_m, media)
        t[nombre] = t[g].assign(periodo=periodo).merge(
            mes[[*g, "periodo", nombre]], on=[*g, "periodo"], how="left")[nombre].to_numpy("float32")
        tabla = suavizada(total["sum"], total["size"], media).rename(nombre).reset_index()
        for o in sal:
            o[nombre] = o[g].merge(tabla, on=g, how="left")[nombre].fillna(media).to_numpy("float32")
    return t, sal


def medir(y, pred, prob=None):
    tn, fp, fn, vp = confusion_matrix(y, pred).ravel().tolist()
    p, r = vp / (vp + fp) if vp + fp else 0, vp / (vp + fn)
    out = {"VN": tn, "FP": fp, "FN": fn, "VP": vp, "exactitud": (vp + tn) / len(y), "precision": p, "recall": r,
           "F1": 2 * p * r / (p + r) if p + r else 0}
    if prob is not None:
        out["AUC"] = float(roc_auc_score(y, prob))
        out["PR_AUC"] = float(average_precision_score(y, prob))
    return {k: round(v, 4) if isinstance(v, float) else v for k, v in out.items()}


def main():
    d = cargar()
    (tr, va, te), nombre = partir(d)
    res = {"particion": nombre, "n": [len(tr), len(va), len(te)],
           "pct_retrasados": [round(float(x.y.mean() * 100), 2) for x in (tr, va, te)]}
    tr_h, (va_h, te_h) = historial(tr, [va, te])
    mu = tr_h.sample(min(MUESTRA, len(tr_h)), random_state=SEMILLA)

    # Referencias
    res["prueba"] = {"Ref. 1: nunca retrasado": medir(te.y, np.zeros(len(te), int))}
    regla = tr.groupby(["Origin", "Dest", "franja_horaria"], observed=True).y.mean().rename("t").reset_index()
    t = te[["Origin", "Dest", "franja_horaria"]].merge(regla, how="left").t.fillna(0).to_numpy()
    res["prueba"]["Ref. 2: ruta × franja > 30%"] = medir(te.y, (t > 0.30).astype(int))

    modelos = {
        "Regresión logística": make_pipeline(StandardScaler(), LogisticRegression(max_iter=500)),
        "Random Forest": RandomForestClassifier(200, max_depth=16, min_samples_leaf=50, n_jobs=-1, random_state=SEMILLA),
        "Gradient Boosting": HistGradientBoostingClassifier(max_iter=300, learning_rate=0.06, min_samples_leaf=200,
                                                            early_stopping=False, random_state=SEMILLA),
    }
    (RAIZ / "models").mkdir(exist_ok=True)
    res["validacion"], res["umbral"], prob_te = {}, {}, {}
    for n, m in modelos.items():
        m.fit(mu[VARS], mu.y)
        pv = m.predict_proba(va_h[VARS])[:, 1]
        p, r, u = precision_recall_curve(va_h.y, pv)
        f = 2 * p * r / np.maximum(p + r, 1e-9)
        umbral = float(u[f[:-1].argmax()])
        prob_te[n] = m.predict_proba(te_h[VARS])[:, 1]
        res["umbral"][n] = round(umbral, 4)
        res["validacion"][n] = medir(va_h.y, (pv >= umbral).astype(int), pv)
        res["prueba"][n] = medir(te_h.y, (prob_te[n] >= umbral).astype(int), prob_te[n])
        joblib.dump({"modelo": m, "umbral": umbral, "variables": VARS}, RAIZ / "models" / f"{n.lower().replace(' ', '_').replace('ó', 'o').replace('í', 'i')}.joblib", compress=3)
        print(n, res["prueba"][n], flush=True)

    # El ganador se elige en validación, no en prueba.
    g = max(res["validacion"], key=lambda n: res["validacion"][n]["F1"])
    res["elegido"] = g
    pred = (prob_te[g] >= res["umbral"][g]).astype(int)
    z = te_h.assign(prob=prob_te[g], pred=pred)
    res["por_mes_prueba"] = {int(k): medir(x.y, x.pred, x.prob) for k, x in z.groupby(z.FlightDate.dt.month)}
    res["por_aerolinea_prueba"] = {k: medir(x.y, x.pred, x.prob) for k, x in z.groupby("Reporting_Airline", observed=True) if len(x) > 1000}
    z["decil"] = pd.qcut(z.prob, 10, labels=False, duplicates="drop") + 1
    res["retraso_real_por_decil"] = (z.groupby("decil").y.mean() * 100).round(2).to_dict()
    sub = va_h.sample(100_000, random_state=SEMILLA)
    imp = permutation_importance(modelos[g], sub[VARS], sub.y, scoring="roc_auc", n_repeats=3, random_state=SEMILLA, n_jobs=1)
    imp = pd.Series(imp.importances_mean, VARS).sort_values(ascending=False)
    res["importancia_caida_AUC"] = imp.round(4).to_dict()
    (REPORTES / "modelos_metricas.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")

    plt.rcParams.update({"font.size": 10, "figure.dpi": 150, "axes.titlelocation": "left", "axes.titleweight": "bold"})
    fig, axs = plt.subplots(1, 3, figsize=(11, 3.8))
    for ax, n in zip(axs, modelos):
        q = res["prueba"][n]
        c = np.array([[q["VN"], q["FP"]], [q["FN"], q["VP"]]])
        pct = c / c.sum(axis=1, keepdims=True)
        ax.imshow(pct, cmap="Blues", vmin=0, vmax=1)
        for i in range(2):
            for j in range(2):
                ax.text(j, i, f"{c[i, j]:,}\n{pct[i, j]:.0%}", ha="center", va="center", color="white" if pct[i, j] > .6 else "#191919")
        ax.set_xticks([0, 1], ["A tiempo", "Retrasado"])
        ax.set_yticks([0, 1], ["A tiempo", "Retrasado"])
        ax.set(title=n, xlabel="Predicho", ylabel="Real" if ax is axs[0] else "")
        ax.tick_params(length=0)
    fig.tight_layout()
    fig.savefig(FIGURAS / "fase5_matrices_confusion.png", bbox_inches="tight", facecolor="white")
    fig, ax = plt.subplots(figsize=(7, 3.6))
    i = imp.iloc[::-1]
    ax.barh([NOMBRES[k] for k in i.index], i.values, color="#257de0", height=0.65)
    ax.spines[["top", "right"]].set_visible(False)
    ax.set(title=f"Qué variables pesan más ({g})", xlabel="Caída del AUC al desordenar la variable")
    fig.tight_layout()
    fig.savefig(FIGURAS / "fase5_importancia.png", bbox_inches="tight", facecolor="white")
    print(json.dumps({k: v for k, v in res.items() if k not in ("por_aerolinea_prueba",)}, indent=0, ensure_ascii=False))


if __name__ == "__main__":
    main()
