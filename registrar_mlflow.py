
from pathlib import Path
import hashlib
import json
import os
import mlflow
import pandas as pd

BASE = Path(__file__).resolve().parents[1]
MODELOS = BASE / "modelos"

mlflow.set_tracking_uri(
    f"sqlite:///{(BASE / 'mlflow.db').as_posix()}"
)

mlflow.set_experiment("Malta Predictiva - CI/CD sintetico")

commit = os.getenv("GITHUB_SHA", "local")
ejecucion = os.getenv("GITHUB_RUN_NUMBER", "local")
version = f"1.2.0-ci.{ejecucion}"

metricas = pd.read_csv(
    MODELOS / "metricas_finales.csv"
)

# Generar manifiesto de integridad
manifiesto = {
    "version": version,
    "commit": commit,
    "origen": "Datos sinteticos",
    "artefactos": {}
}

for archivo in sorted(MODELOS.iterdir()):

    if archivo.is_file() and archivo.name != "manifiesto_version.json":

        manifiesto["artefactos"][archivo.name] = {
            "sha256": hashlib.sha256(
                archivo.read_bytes()
            ).hexdigest(),
            "bytes": archivo.stat().st_size
        }

(MODELOS / "manifiesto_version.json").write_text(
    json.dumps(manifiesto, indent=4),
    encoding="utf-8"
)

# Registrar resultados de la ejecución
with mlflow.start_run(run_name=version) as run:

    mlflow.set_tags({
        "version": version,
        "commit": commit,
        "entorno": "CI/CD",
        "origen": "Sintetico"
    })

    mlflow.log_params({
        "registros_entrenamiento": 300,
        "registros_prueba": 100,
        "variables_entrada": 7,
        "indicadores": 10
    })

    for _, fila in metricas.iterrows():

        indicador = fila["Indicador"]

        mlflow.log_metrics({
            f"mae_base_{indicador}":
                float(fila["MAE base prueba"]),

            f"mae_final_{indicador}":
                float(fila["MAE final prueba"]),

            f"mejora_{indicador}":
                float(fila["Mejora (%)"])
        })

    mlflow.log_artifacts(
        str(MODELOS),
        artifact_path="modelos"
    )

    print("Run ID:", run.info.run_id)

print("Version registrada:", version)
print("Commit:", commit)
print("Registro MLflow completado.")
