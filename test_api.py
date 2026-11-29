
import json
import math
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from api import app

BASE_DIR = Path(__file__).resolve().parents[1]

cliente = TestClient(app)

with open(BASE_DIR / "modelos" / "configuracion.json",
          encoding="utf-8") as f:
    configuracion = json.load(f)

with open(BASE_DIR / "modelos" / "referencia_base.json",
          encoding="utf-8") as f:
    referencia = json.load(f)

with open(BASE_DIR / "modelos" / "limites_operativos.json",
          encoding="utf-8") as f:
    limites = json.load(f)


# Construir una entrada válida dentro de los rangos históricos
@pytest.fixture
def entrada_valida():

    entrada = {
        "variedad": next(
            iter(referencia["medianas_por_variedad"])
        )
    }

    for variable, rango in limites.items():
        entrada[variable] = (
            rango["minimo_historico"] +
            rango["maximo_historico"]
        ) / 2

    return entrada


# Prueba 1: disponibilidad de la API
def test_api_disponible():
    respuesta = cliente.get("/")
    assert respuesta.status_code == 200


# Prueba 2: disponibilidad de la interfaz web
def test_interfaz_web():
    respuesta = cliente.get("/app")
    assert respuesta.status_code == 200


# Prueba 3: documentación de la API
def test_openapi():
    respuesta = cliente.get("/openapi.json")
    assert respuesta.status_code == 200
    assert "/predecir" in respuesta.json()["paths"]


# Prueba 4: predicción válida
def test_prediccion_valida(entrada_valida):
    respuesta = cliente.post(
        "/predecir", json=entrada_valida
    )
    assert respuesta.status_code == 200


# Prueba 5: verificar los diez indicadores
def test_indicadores_completos(entrada_valida):
    respuesta = cliente.post(
        "/predecir", json=entrada_valida
    )

    assert respuesta.status_code == 200

    predicciones = respuesta.json()["predicciones"]

    assert set(predicciones) == set(
        configuracion["indicadores"]
    )


# Prueba 6: resultados numéricos y finitos
def test_predicciones_numericas(entrada_valida):
    respuesta = cliente.post(
        "/predecir", json=entrada_valida
    )

    assert respuesta.status_code == 200

    for valor in respuesta.json()["predicciones"].values():
        assert isinstance(valor, (int, float))
        assert math.isfinite(valor)


# Prueba 7: tamaño de batch negativo
def test_batch_negativo(entrada_valida):
    entrada_valida["batch_size"] = -100

    respuesta = cliente.post(
        "/predecir", json=entrada_valida
    )
    assert respuesta.status_code == 422


# Prueba 8: temperatura fuera de rango
def test_temperatura_extrema(entrada_valida):
    entrada_valida["temp_curado"] = 200

    respuesta = cliente.post(
        "/predecir", json=entrada_valida
    )
    assert respuesta.status_code == 422


# Prueba 9: información incompleta
def test_datos_incompletos(entrada_valida):
    del entrada_valida["temp_inicio"]

    respuesta = cliente.post(
        "/predecir", json=entrada_valida
    )
    assert respuesta.status_code == 422


# Prueba 10: tipo de dato incorrecto
def test_tipo_incorrecto(entrada_valida):
    entrada_valida["batch_size"] = "incorrecto"

    respuesta = cliente.post(
        "/predecir", json=entrada_valida
    )
    assert respuesta.status_code == 422


# Prueba 11: reproducibilidad de predicciones
def test_reproducibilidad(entrada_valida):

    primera = cliente.post(
        "/predecir", json=entrada_valida
    )

    segunda = cliente.post(
        "/predecir", json=entrada_valida
    )

    assert primera.status_code == 200
    assert segunda.status_code == 200
    assert primera.json() == segunda.json()


# Prueba 12: existencia de modelos seleccionados
def test_artefactos_modelos():

    for indicador, tipo in (
        configuracion["modelos_seleccionados"].items()
    ):

        if tipo == "Random Forest":
            archivo = f"rf_{indicador}.joblib"

        elif tipo == "Extra Trees":
            archivo = f"et_{indicador}.joblib"

        else:
            continue

        assert (BASE_DIR / "modelos" / archivo).is_file()
