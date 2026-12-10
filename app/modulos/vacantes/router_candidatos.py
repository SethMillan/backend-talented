"""Rutas para que la empresa vea a los candidatos de sus vacantes y les dé seguimiento."""
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.cuenta import Cuenta, requerir_rol
from app.core.db import obtener_sesion
from app.modulos.vacantes import candidatos

router = APIRouter(prefix="/empresa/candidatos", tags=["empresa · candidatos"])
solo_reclutador = requerir_rol("reclutador")


@router.get("")
def mis_candidatos(
    vacante_id: UUID | None = None,
    estado: candidatos.EstadoSeguimiento | None = Query(default=None, description="nuevo, guardado o descartado"),
    minimo: float = Query(default=0, ge=0, le=100, description="Porcentaje mínimo de coincidencia"),
    limite: int = Query(default=100, ge=1, le=300),
    cuenta: Cuenta = Depends(solo_reclutador),
    sesion: Session = Depends(obtener_sesion),
):
    """Estudiantes que coinciden con las vacantes de la empresa, de mayor a menor coincidencia.
    Solo trae lo que cada estudiante dejó visible; nunca su correo. `conteo` resume el seguimiento."""
    return candidatos.listar(sesion, cuenta, vacante_id=vacante_id, estado=estado, minimo=minimo, limite=limite)


@router.get("/{estudiante_id}")
def ver_candidato(estudiante_id: UUID, vacante_id: UUID, cuenta: Cuenta = Depends(solo_reclutador),
                  sesion: Session = Depends(obtener_sesion)):
    """Perfil del candidato filtrado por su visibilidad, su coincidencia con la vacante y, si lo compartió,
    el nivel (bajo, medio, alto) de cada rasgo del Big Five."""
    return candidatos.detalle(sesion, cuenta, estudiante_id, vacante_id)


class Seguimiento(BaseModel):
    vacante_id: UUID
    estado: candidatos.EstadoSeguimiento


@router.put("/{estudiante_id}/seguimiento")
def seguir_candidato(estudiante_id: UUID, datos: Seguimiento, cuenta: Cuenta = Depends(solo_reclutador),
                     sesion: Session = Depends(obtener_sesion)):
    """Marca al candidato como nuevo, guardado o descartado para esa vacante (privado de la empresa)."""
    return candidatos.cambiar_seguimiento(sesion, cuenta, estudiante_id, datos.vacante_id, datos.estado)
