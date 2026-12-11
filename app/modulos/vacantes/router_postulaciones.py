"""Rutas de postulaciones (estudiante) e invitaciones (estudiante y empresa)."""
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.cuenta import Cuenta, requerir_rol
from app.core.db import obtener_sesion
from app.modulos.vacantes import postulaciones

router = APIRouter(tags=["postulaciones"])
solo_estudiante = requerir_rol("estudiante")
solo_reclutador = requerir_rol("reclutador")


@router.get("/vacantes/{vacante_id}/postulacion")
def ver_postulacion(vacante_id: UUID, cuenta: Cuenta = Depends(solo_estudiante), sesion: Session = Depends(obtener_sesion)):
    """Si el estudiante se postuló a la vacante y si la empresa lo invitó (cada uno puede ser null)."""
    return postulaciones.estado(sesion, cuenta, vacante_id)


@router.post("/vacantes/{vacante_id}/postulacion")
def postularme(vacante_id: UUID, cuenta: Cuenta = Depends(solo_estudiante), sesion: Session = Depends(obtener_sesion)):
    """Registra la postulación (o la reactiva si la había retirado). Devuelve el enlace para completar la solicitud."""
    return postulaciones.postular(sesion, cuenta, vacante_id)


@router.delete("/vacantes/{vacante_id}/postulacion")
def retirar_postulacion(vacante_id: UUID, cuenta: Cuenta = Depends(solo_estudiante), sesion: Session = Depends(obtener_sesion)):
    """Marca la postulación como retirada; la empresa deja de verla como postulada."""
    return postulaciones.retirar(sesion, cuenta, vacante_id)


@router.get("/postulaciones")
def mis_postulaciones(cuenta: Cuenta = Depends(solo_estudiante), sesion: Session = Depends(obtener_sesion)):
    """Vacantes a las que el estudiante se postuló, de la más reciente a la más antigua."""
    return postulaciones.mis_postulaciones(sesion, cuenta)


@router.get("/invitaciones")
def mis_invitaciones(cuenta: Cuenta = Depends(solo_estudiante), sesion: Session = Depends(obtener_sesion)):
    """Invitaciones de empresas a postularse a sus vacantes."""
    return postulaciones.mis_invitaciones(sesion, cuenta)


@router.put("/invitaciones/{invitacion_id}/vista")
def marcar_invitacion_vista(invitacion_id: UUID, cuenta: Cuenta = Depends(solo_estudiante),
                            sesion: Session = Depends(obtener_sesion)):
    return postulaciones.marcar_vista(sesion, cuenta, invitacion_id)


class Invitacion(BaseModel):
    vacante_id: UUID
    mensaje: str | None = Field(default=None, max_length=1000)


@router.post("/empresa/candidatos/{estudiante_id}/invitacion", status_code=201)
def invitar_candidato(estudiante_id: UUID, datos: Invitacion, cuenta: Cuenta = Depends(solo_reclutador),
                      sesion: Session = Depends(obtener_sesion)):
    """Invita al candidato a postularse a una vacante vigente. Solo si el estudiante acepta contacto de empresas."""
    return postulaciones.invitar(sesion, cuenta, estudiante_id, datos.vacante_id, datos.mensaje)
