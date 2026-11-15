"""
Servicio mock del Equipo Lupa - IMACASA PC08 Enderezado.

Solo dos endpoints:
  GET /health  publico    -> 200 {"status": "ok"}
  GET /info    protegido  -> 401 sin credenciales | 200 {equipo, estacion, version, timestamp}

Autenticacion de /info: token Bearer (Authorization: Bearer <token>).
El token se lee de la variable de entorno API_TOKEN; nunca va en el codigo ni en la imagen.
"""
from __future__ import annotations

import hmac
import os
from datetime import datetime, timezone

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

EQUIPO = os.environ.get("EQUIPO", "Lupa")
ESTACION = os.environ.get("ESTACION", "PC08 Enderezado")
VERSION = os.environ.get("VERSION", "0.1.0")
API_TOKEN = os.environ.get("API_TOKEN", "")

app = FastAPI(title="Lupa PC08 mock", version=VERSION, docs_url=None, redoc_url=None, openapi_url=None)


def _unauthorized(detail: str) -> JSONResponse:
    return JSONResponse(
        status_code=401,
        content={"detail": detail},
        headers={"WWW-Authenticate": 'Bearer realm="lupa-pc08"'},
    )


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/info")
def info(request: Request):
    header = request.headers.get("authorization", "")
    scheme, _, token = header.partition(" ")
    if scheme.lower() != "bearer" or not token:
        return _unauthorized("Falta el token Bearer")
    # Comparacion en tiempo constante; si API_TOKEN esta vacio, nadie entra.
    if not API_TOKEN or not hmac.compare_digest(token.strip().encode(), API_TOKEN.encode()):
        return _unauthorized("Token invalido")
    return {
        "equipo": EQUIPO,
        "estacion": ESTACION,
        "version": VERSION,
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
