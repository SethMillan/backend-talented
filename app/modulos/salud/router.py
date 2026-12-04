"""Endpoint de salud: confirma que la API está viva y que alcanza la base de datos."""
from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.db import obtener_sesion

router = APIRouter(tags=["salud"])


@router.get("/salud")
def salud(sesion: Session = Depends(obtener_sesion)):
    try:
        version = sesion.execute(text("select current_setting('server_version')")).scalar_one()
        extensiones = sesion.execute(
            text("select extname from pg_extension where extname in ('citext', 'vector') order by 1")
        ).scalars().all()
    except Exception as error:  # la base no responde
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"estado": "error", "base_de_datos": "sin conexión", "detalle": str(error.__class__.__name__)},
        )
    return {"estado": "ok", "base_de_datos": "ok", "postgres": version, "extensiones": extensiones}
