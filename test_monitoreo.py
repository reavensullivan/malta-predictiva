
import json

from pathlib import Path
from fastapi.testclient import TestClient
from prometheus_client.parser import text_string_to_metric_families
from api import app

cliente = TestClient(app)

# Entrada sintetica para pruebas funcionales
DATOS_VALIDOS = {
    "variedad": "VARIEDAD_PRUEBA",
    "batch_size": 300,
    "tiempo_calentamiento": 7,
    "tiempo_curado": 5,
    "temp_inicio": 40,
    "temp_curado": 82,
    "temp_pre_quiebre": 62
}


def obtener_metricas():
    respuesta = cliente.get("/metrics")
    assert respuesta.status_code == 200

    return {
        (muestra.name, tuple(sorted(muestra.labels.items()))):
        muestra.value
        for familia in text_string_to_metric_families(respuesta.text)
        for muestra in familia.samples
    }


def test_endpoint_metricas():
    respuesta = cliente.get("/metrics")

    assert respuesta.status_code == 200
    assert "malta_solicitudes" in respuesta.text
    assert "malta_latencia_segundos" in respuesta.text
    assert "malta_solicitudes_activas" in respuesta.text


def test_contador_predicciones_exitosas():
    clave = (
        "malta_predicciones_total",
        (("resultado", "exitosa"),)
    )

    antes = obtener_metricas().get(clave, 0)

    respuesta = cliente.post("/predecir", json=DATOS_VALIDOS)
    assert respuesta.status_code == 200

    despues = obtener_metricas().get(clave, 0)

    assert despues == antes + 1


def test_contador_predicciones_rechazadas():
    clave = (
        "malta_predicciones_total",
        (("resultado", "rechazada"),)
    )

    antes = obtener_metricas().get(clave, 0)

    datos = DATOS_VALIDOS.copy()
    datos["batch_size"] = -100

    respuesta = cliente.post("/predecir", json=datos)
    assert respuesta.status_code == 422

    despues = obtener_metricas().get(clave, 0)

    assert despues == antes + 1


def test_identificador_solicitud():
    respuesta = cliente.post("/predecir", json=DATOS_VALIDOS)

    assert respuesta.status_code == 200
    assert respuesta.headers.get("X-Request-ID")


def test_identificadores_unicos():
    respuesta_1 = cliente.get("/")
    respuesta_2 = cliente.get("/")

    assert respuesta_1.headers["X-Request-ID"] != (
        respuesta_2.headers["X-Request-ID"]
    )


def test_versionamiento():
    respuesta = cliente.get("/")

    assert app.version == "1.2.0"
    assert respuesta.headers["X-System-Version"] == "1.2.0"
    assert respuesta.headers["X-Model-Version"] == "1.1.0"


def test_registro_auditoria():
    respuesta = cliente.post("/predecir", json=DATOS_VALIDOS)

    assert respuesta.status_code == 200

    identificador = respuesta.headers["X-Request-ID"]

    ruta = Path("monitoreo/auditoria_api.jsonl")

    assert ruta.exists()

    eventos = [
        json.loads(linea)
        for linea in ruta.read_text(encoding="utf-8").splitlines()
        if linea.strip()
    ]

    coincidencias = [
        evento for evento in eventos
        if evento["request_id"] == identificador
    ]

    assert len(coincidencias) == 1
    assert coincidencias[0]["estado_http"] == 200
    assert coincidencias[0]["version_sistema"] == "1.2.0"
    assert coincidencias[0]["latencia_ms"] >= 0


def test_confidencialidad_auditoria():
    respuesta = cliente.post("/predecir", json=DATOS_VALIDOS)

    identificador = respuesta.headers["X-Request-ID"]

    ruta = Path("monitoreo/auditoria_api.jsonl")

    eventos = [
        json.loads(linea)
        for linea in ruta.read_text(encoding="utf-8").splitlines()
        if linea.strip()
    ]

    evento = next(
        e for e in eventos
        if e["request_id"] == identificador
    )

    campos_permitidos = {
        "fecha_utc",
        "request_id",
        "version_sistema",
        "metodo",
        "endpoint",
        "estado_http",
        "latencia_ms",
        "resultado"
    }

    assert set(evento) == campos_permitidos
