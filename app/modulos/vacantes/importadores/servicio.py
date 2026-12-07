"""Ejecuta una importación completa de una fuente y la deja en la auditoría."""
from typing import Literal

import httpx
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.auditoria import registrar_evento
from app.core.config import obtener_configuracion
from app.modulos.vacantes.importadores import adzuna, comun, jooble

IMPORTADORES = {"adzuna": ("Adzuna", adzuna), "jooble": ("Jooble", jooble)}
NombreFuente = Literal["adzuna", "jooble"]


def importar(sesion: Session, fuente: str, *, terminos: list[str] | None = None, paginas: int = 1,
             actor_id=None, actor_rol: str | None = None, cliente: httpx.Client | None = None) -> dict:
    nombre, modulo = IMPORTADORES[fuente]
    if not modulo.configurado():
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, f"Faltan las llaves de {nombre} en el .env")
    terminos = terminos or [t.strip() for t in obtener_configuracion().importacion_terminos.split(",") if t.strip()]
    try:
        externas = modulo.obtener(terminos, paginas, cliente=cliente)
    except httpx.HTTPStatusError as error:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, f"{nombre} respondió {error.response.status_code}") from error
    except httpx.HTTPError as error:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, f"No se pudo conectar con {nombre}") from error
    conteo = comun.guardar(sesion, nombre, externas)
    conteo["vencidas"] = comun.marcar_vencidas(sesion)
    conteo["recibidas"] = len(externas)
    registrar_evento(sesion, actor_id=actor_id, actor_rol=actor_rol, accion="importar_vacantes", entidad="fuente",
                     detalle={"fuente": nombre, "terminos": terminos, **conteo})
    sesion.commit()
    return {"fuente": nombre, **conteo}
