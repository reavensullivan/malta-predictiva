
import json
import math
from pathlib import Path

import pandas as pd
import pytest
import sklearn

BASE_DIR = Path(__file__).resolve().parents[1]
MODELOS = BASE_DIR / "modelos"


def cargar_json(nombre):
    with open(MODELOS / nombre, encoding="utf-8") as f:
        return json.load(f)


configuracion = cargar_json("configuracion.json")
referencia = cargar_json("referencia_base.json")
limites = cargar_json("limites_operativos.json")


# Prueba 1: estructura de las variables de entrada
def test_variables_entrada():
    variables = configuracion["variables_entrada"]

    assert len(variables) == 7
    assert len(set(variables)) == 7
    assert "variedad" in variables


# Prueba 2: estructura de los indicadores
def test_indicadores_salida():
    indicadores = configuracion["indicadores"]

    assert len(indicadores) == 10
    assert len(set(indicadores)) == 10


# Prueba 3: consistencia de modelos seleccionados
def test_configuracion_modelos():
    seleccionados = configuracion["modelos_seleccionados"]

    assert set(seleccionados) == set(
        configuracion["indicadores"]
    )

    permitidos = {
        "Random Forest",
        "Extra Trees",
        "Modelo base"
    }

    assert set(seleccionados.values()).issubset(permitidos)


# Prueba 4: cobertura de límites operativos
def test_cobertura_limites():
    variables = set(configuracion["variables_entrada"])
    variables.remove("variedad")

    assert set(limites) == variables


# Prueba 5: coherencia de rangos históricos
def test_integridad_rangos():
    for variable, rango in limites.items():

        assert all(
            math.isfinite(valor)
            for valor in rango.values()
        )

        assert (
            rango["limite_inferior"]
            <= rango["minimo_historico"]
            <= rango["maximo_historico"]
            <= rango["limite_superior"]
        ), variable


# Prueba 6: integridad de medianas generales
def test_mediana_general():
    medianas = referencia["mediana_general"]

    assert set(configuracion["indicadores"]).issubset(
        medianas
    )

    assert all(
        math.isfinite(medianas[indicador])
        for indicador in configuracion["indicadores"]
    )


# Prueba 7: integridad de medianas por variedad
def test_medianas_variedad():
    variedades = referencia["medianas_por_variedad"]

    assert len(variedades) > 0

    for variedad, medianas in variedades.items():

        assert set(configuracion["indicadores"]).issubset(
            medianas
        )

        assert all(
            math.isfinite(medianas[indicador])
            for indicador in configuracion["indicadores"]
        )


# Prueba 8: compatibilidad de Scikit-learn
def test_version_sklearn():
    assert sklearn.__version__ == (
        configuracion["version_sklearn"]
    )


# Prueba 9: integridad de métricas
def test_metricas():
    metricas = pd.read_csv(
        MODELOS / "metricas_finales.csv"
    )

    assert len(metricas) == 10
    assert not metricas.isna().any().any()
    assert not metricas.duplicated().any()

    assert set(metricas["Indicador"]) == set(
        configuracion["indicadores"]
    )

    for columna in ["MAE base prueba", "MAE final prueba"]:
        assert (metricas[columna] >= 0).all()
        assert metricas[columna].map(math.isfinite).all()


# Prueba 10: consistencia del porcentaje de mejora
def test_calculo_mejora():
    metricas = pd.read_csv(
        MODELOS / "metricas_finales.csv"
    )

    mejora_calculada = (
        1 - metricas["MAE final prueba"]
        / metricas["MAE base prueba"]
    ) * 100

    assert mejora_calculada.tolist() == pytest.approx(
        metricas["Mejora (%)"].tolist(),
        abs=0.05
    )
