"""Rutas de coincidencias para el estudiante."""
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.cuenta import Cuenta, requerir_rol
from app.core.db import obtener_sesion
from app.modulos.matching import servicio
from app.modulos.vacantes import consulta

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


@router.get("/coincidencias/recomendadas")
def vacantes_recomendadas(
    limite: int = Query(default=10, ge=1, le=50),
    minimo: float = Query(default=40, ge=0, le=100, description="Porcentaje mínimo de coincidencia"),
    cuenta: Cuenta = Depends(solo_estudiante),
    sesion: Session = Depends(obtener_sesion),
):
    """Las vacantes vigentes con mayor coincidencia con tu perfil."""
    r = consulta.listar(
        sesion, q=None, estado_mx=None, ciudad=None, modalidad=None, tipo=None, carrera=None, habilidad_id=None,
        empresa_id=None, pagina=1, por_pagina=limite, estudiante_id=cuenta.id, ordenar="coincidencia", minimo_coincidencia=minimo,
    )
    return r["vacantes"]
