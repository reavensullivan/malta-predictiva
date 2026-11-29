
from pathlib import Path
import json
import joblib
import numpy as np
import pandas as pd
import sklearn

from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder
from sklearn.pipeline import Pipeline
from sklearn.ensemble import RandomForestRegressor, ExtraTreesRegressor
from sklearn.metrics import mean_absolute_error

BASE = Path(__file__).resolve().parents[1]
MODELOS = BASE / "modelos"
MODELOS.mkdir(exist_ok=True)

rng = np.random.default_rng(42)

# Configuración completamente ficticia
rangos = {
    "batch_size": (100, 500),
    "tiempo_calentamiento": (2, 12),
    "tiempo_curado": (3, 8),
    "temp_inicio": (30, 50),
    "temp_curado": (75, 90),
    "temp_pre_quiebre": (55, 70)
}

variables = ["variedad"] + list(rangos)

seleccion = {
    "extracto": "Random Forest",
    "color": "Random Forest",
    "kolbach": "Random Forest",
    "fan": "Modelo base",
    "beta_glucanos": "Extra Trees",
    "poder_diastasico": "Modelo base",
    "pugs": "Modelo base",
    "wugs": "Modelo base",
    "friabilidad": "Random Forest",
    "pasamalla": "Modelo base"
}

indicadores = list(seleccion)

# Generar datos artificiales
n = 400

datos = pd.DataFrame({
    "variedad": rng.choice(
        ["Sintetica_A", "Sintetica_B", "Sintetica_C"],
        size=n
    )
})

for variable, (minimo, maximo) in rangos.items():
    datos[variable] = rng.uniform(minimo, maximo, n)

# Relaciones matemáticas ficticias para las pruebas
datos["extracto"] = (
    80 + 0.2 * datos["tiempo_curado"]
    + rng.normal(0, 0.5, n)
)

datos["color"] = (
    2 + 0.15 * datos["tiempo_curado"]
    + rng.normal(0, 0.2, n)
)

datos["kolbach"] = (
    35 + 0.4 * datos["tiempo_calentamiento"]
    + rng.normal(0, 1, n)
)

datos["fan"] = rng.uniform(120, 180, n)

datos["beta_glucanos"] = (
    150 - 5 * datos["tiempo_calentamiento"]
    + rng.normal(0, 5, n)
)

datos["poder_diastasico"] = rng.uniform(200, 300, n)
datos["pugs"] = rng.uniform(1, 8, n)
datos["wugs"] = rng.uniform(1, 8, n)

datos["friabilidad"] = (
    75 + datos["tiempo_curado"]
    + rng.normal(0, 1, n)
)

datos["pasamalla"] = rng.uniform(0.1, 1, n)

# Validar calidad de datos sintéticos
assert datos.shape == (400, 17)
assert not datos.isna().any().any()
assert not datos.duplicated().any()
assert np.isfinite(
    datos.select_dtypes(include="number")
).all().all()

for variable, (minimo, maximo) in rangos.items():
    assert datos[variable].between(minimo, maximo).all()

# Separar entrenamiento y prueba
train = datos.iloc[:300].copy()
test = datos.iloc[300:].copy()

X_train = train[variables]
X_test = test[variables]

# Calcular referencias base
referencia = {
    "mediana_general": train[indicadores].median().to_dict(),
    "medianas_por_variedad": (
        train.groupby("variedad")[indicadores]
        .median()
        .to_dict(orient="index")
    )
}

resultados = []

# Entrenar modelos sintéticos
for indicador, tipo in seleccion.items():

    pred_base = [
        referencia["medianas_por_variedad"]
        .get(v, referencia["mediana_general"])[indicador]
        for v in X_test["variedad"]
    ]

    mae_base = mean_absolute_error(
        test[indicador], pred_base
    )

    if tipo == "Modelo base":

        pred_final = pred_base

    else:

        preprocesador = ColumnTransformer([
            (
                "categoricas",
                OneHotEncoder(handle_unknown="ignore"),
                ["variedad"]
            ),
            (
                "numericas",
                "passthrough",
                list(rangos)
            )
        ])

        if tipo == "Random Forest":
            estimador = RandomForestRegressor(
                n_estimators=30,
                random_state=42
            )
            prefijo = "rf"

        else:
            estimador = ExtraTreesRegressor(
                n_estimators=30,
                random_state=42
            )
            prefijo = "et"

        modelo = Pipeline([
            ("preprocesamiento", preprocesador),
            ("modelo", estimador)
        ])

        modelo.fit(X_train, train[indicador])

        pred_final = modelo.predict(X_test)

        joblib.dump(
            modelo,
            MODELOS / f"{prefijo}_{indicador}.joblib"
        )

    mae_final = mean_absolute_error(
        test[indicador], pred_final
    )

    mejora = (1 - mae_final / mae_base) * 100

    resultados.append({
        "Indicador": indicador,
        "Modelo seleccionado": tipo,
        "MAE base prueba": round(mae_base, 6),
        "MAE final prueba": round(mae_final, 6),
        "Mejora (%)": round(mejora, 2)
    })

# Generar configuración sintética
configuracion = {
    "variables_entrada": variables,
    "indicadores": indicadores,
    "modelos_seleccionados": seleccion,
    "version_sklearn": sklearn.__version__,
    "origen": "Datos completamente sinteticos"
}

limites = {
    variable: {
        "minimo_historico": minimo,
        "maximo_historico": maximo,
        "limite_inferior": minimo * 0.9,
        "limite_superior": maximo * 1.1
    }
    for variable, (minimo, maximo) in rangos.items()
}

archivos_json = {
    "configuracion.json": configuracion,
    "referencia_base.json": referencia,
    "limites_operativos.json": limites
}

for nombre, contenido in archivos_json.items():
    (MODELOS / nombre).write_text(
        json.dumps(contenido, indent=4),
        encoding="utf-8"
    )

pd.DataFrame(resultados).to_csv(
    MODELOS / "metricas_finales.csv",
    index=False
)

print("=== GENERACION SINTETICA COMPLETADA ===")
print("Registros generados:", len(datos))
print("Entrenamiento:", len(train))
print("Prueba:", len(test))
print("Variables de entrada:", len(variables))
print("Indicadores:", len(indicadores))
print("Valores nulos:", datos.isna().sum().sum())
print("Duplicados:", datos.duplicated().sum())
print("Modelos entrenados:", 5)
print("Indicadores con modelo base:", 5)
print("Origen: DATOS SINTETICOS")
