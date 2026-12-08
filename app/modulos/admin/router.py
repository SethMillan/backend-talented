"""Rutas del panel de administración (solo rol administrador)."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.cuenta import Cuenta
from app.core.db import obtener_sesion
from app.modulos.admin import metricas
from app.modulos.admin.comun import solo_admin

router = APIRouter(prefix="/admin", tags=["administración"])


@router.get("/metricas")
def panel_metricas(_: Cuenta = Depends(solo_admin), sesion: Session = Depends(obtener_sesion)):
    """Usuarios, empresas, vacantes, perfiles, coincidencias, insignias y reseñas en una sola respuesta."""
    return metricas.obtener(sesion)
