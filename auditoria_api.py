
import json
import time
import uuid
import logging

from datetime import datetime, timezone
from pathlib import Path
from fastapi import Request

VERSION_SISTEMA = "1.2.0"

# Configurar almacenamiento de eventos
CARPETA = Path(__file__).resolve().parent / "monitoreo"
CARPETA.mkdir(exist_ok=True)

RUTA_LOG = CARPETA / "auditoria_api.jsonl"

logger = logging.getLogger("malta_auditoria")
logger.setLevel(logging.INFO)
logger.propagate = False

if not logger.handlers:
    handler = logging.FileHandler(
        RUTA_LOG,
        encoding="utf-8"
    )
    handler.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(handler)


def configurar_auditoria(app):

    @app.middleware("http")
    async def registrar_evento(request: Request, call_next):

        identificador = str(uuid.uuid4())
        inicio = time.perf_counter()
        estado = 500

        try:
            respuesta = await call_next(request)
            estado = respuesta.status_code

            respuesta.headers["X-Request-ID"] = identificador
            respuesta.headers["X-System-Version"] = VERSION_SISTEMA
            respuesta.headers["X-Model-Version"] = "1.1.0"

            return respuesta

        finally:
            duracion = (time.perf_counter() - inicio) * 1000

            ruta = request.scope.get("route")
            endpoint = getattr(ruta, "path", "desconocido")

            evento = {
                "fecha_utc": datetime.now(timezone.utc).isoformat(),
                "request_id": identificador,
                "version_sistema": VERSION_SISTEMA,
                "metodo": request.method,
                "endpoint": endpoint,
                "estado_http": estado,
                "latencia_ms": round(duracion, 4),
                "resultado": (
                    "exitoso" if estado < 400
                    else "rechazado" if estado < 500
                    else "error"
                )
            }

            logger.info(json.dumps(evento, ensure_ascii=False))
