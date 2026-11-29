
import time

from fastapi import Request, Response
from prometheus_client import (
    Counter,
    Histogram,
    Gauge,
    CollectorRegistry,
    generate_latest,
    CONTENT_TYPE_LATEST
)

# Registro independiente de metricas
registro = CollectorRegistry()

SOLICITUDES = Counter(
    "malta_solicitudes_total",
    "Total de solicitudes HTTP",
    ["metodo", "endpoint", "estado"],
    registry=registro
)

LATENCIA = Histogram(
    "malta_latencia_segundos",
    "Tiempo de respuesta de la API",
    ["endpoint"],
    buckets=(0.01, 0.025, 0.05, 0.1, 0.2,
             0.3, 0.5, 1, 2, 5),
    registry=registro
)

SOLICITUDES_ACTIVAS = Gauge(
    "malta_solicitudes_activas",
    "Solicitudes en procesamiento",
    registry=registro
)

PREDICCIONES = Counter(
    "malta_predicciones_total",
    "Resultados de las solicitudes de prediccion",
    ["resultado"],
    registry=registro
)


def configurar_monitoreo(app):

    @app.middleware("http")
    async def medir_solicitud(request: Request, call_next):

        if request.url.path == "/metrics":
            return await call_next(request)

        inicio = time.perf_counter()
        estado = 500

        SOLICITUDES_ACTIVAS.inc()

        try:
            respuesta = await call_next(request)
            estado = respuesta.status_code
            return respuesta

        finally:
            duracion = time.perf_counter() - inicio

            ruta = request.scope.get("route")
            endpoint = getattr(ruta, "path", "desconocido")

            SOLICITUDES.labels(
                metodo=request.method,
                endpoint=endpoint,
                estado=str(estado)
            ).inc()

            LATENCIA.labels(
                endpoint=endpoint
            ).observe(duracion)

            SOLICITUDES_ACTIVAS.dec()

            if endpoint == "/predecir":

                if estado == 200:
                    resultado = "exitosa"
                elif estado == 422:
                    resultado = "rechazada"
                else:
                    resultado = "error"

                PREDICCIONES.labels(
                    resultado=resultado
                ).inc()

    @app.get("/metrics", include_in_schema=False)
    def obtener_metricas():
        return Response(
            content=generate_latest(registro),
            media_type=CONTENT_TYPE_LATEST
        )
