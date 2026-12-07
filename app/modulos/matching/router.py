"""Rutas de coincidencias para el estudiante."""
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.cuenta import Cuenta, requerir_rol
from app.core.db import obtener_sesion
from app.modulos.matching import servicio

router = APIRouter(tags=["coincidencias"])
solo_estudiante = requerir_rol("estudiante")


@router.get("/vacantes/{vacante_id}/coincidencia")
def coincidencia_con_vacante(vacante_id: UUID, cuenta: Cuenta = Depends(solo_estudiante), sesion: Session = Depends(obtener_sesion)):
    """Porcentaje de coincidencia, habilidades que cumples y lo que te falta (brechas) para esta vacante."""
    return servicio.detalle(sesion, cuenta, vacante_id)


class MarcaBrecha(BaseModel):
    incorrecta: bool = True


@router.patch("/coincidencias/brechas/{gap_id}")
def marcar_brecha(gap_id: UUID, marca: MarcaBrecha, cuenta: Cuenta = Depends(solo_estudiante), sesion: Session = Depends(obtener_sesion)):
    """Marca una brecha como incorrecta (queda 'disputado') o la reabre."""
    return servicio.marcar_brecha(sesion, cuenta, gap_id, marca.incorrecta)
