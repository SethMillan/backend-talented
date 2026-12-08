"""Rutas del panel de administración (solo rol administrador)."""
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.core.cuenta import Cuenta
from app.core.db import obtener_sesion
from app.modulos.admin import metricas
from app.modulos.admin import vacantes as adm_vacantes
from app.modulos.admin.comun import Motivo, solo_admin

router = APIRouter(prefix="/admin", tags=["administración"])


@router.get("/metricas")
def panel_metricas(_: Cuenta = Depends(solo_admin), sesion: Session = Depends(obtener_sesion)):
    """Usuarios, empresas, vacantes, perfiles, coincidencias, insignias y reseñas en una sola respuesta."""
    return metricas.obtener(sesion)


# ----- Vacantes -----
class CambioEstadoVacante(Motivo):
    estado: Literal["vigente", "pausada", "vencida", "retirada"]


@router.get("/vacantes")
def revisar_vacantes(
    estado: Literal["vigente", "pausada", "vencida", "retirada"] | None = None,
    fuente: str | None = Query(default=None, max_length=40, examples=["Adzuna"]),
    empresa_id: UUID | None = None,
    q: str | None = Query(default=None, max_length=100),
    pagina: int = Query(default=1, ge=1),
    por_pagina: int = Query(default=20, ge=1, le=100),
    _: Cuenta = Depends(solo_admin),
    sesion: Session = Depends(obtener_sesion),
):
    """Todas las vacantes, en cualquier estado y de cualquier fuente."""
    return adm_vacantes.listar(sesion, estado=estado, fuente=fuente, empresa_id=empresa_id, q=q, pagina=pagina, por_pagina=por_pagina)


@router.get("/vacantes/{vacante_id}")
def ver_vacante_admin(vacante_id: UUID, _: Cuenta = Depends(solo_admin), sesion: Session = Depends(obtener_sesion)):
    """Detalle completo con los datos de la empresa y quién la publicó."""
    return adm_vacantes.detalle(sesion, vacante_id)


@router.patch("/vacantes/{vacante_id}/estado")
def cambiar_estado_vacante_admin(vacante_id: UUID, cambio: CambioEstadoVacante, cuenta: Cuenta = Depends(solo_admin), sesion: Session = Depends(obtener_sesion)):
    """Pausar, reactivar, marcar como vencida o retirar una vacante (queda en la bitácora con el motivo)."""
    return adm_vacantes.cambiar_estado(sesion, cuenta, vacante_id, cambio.estado, cambio.motivo)


@router.delete("/vacantes/{vacante_id}", status_code=status.HTTP_204_NO_CONTENT)
def eliminar_vacante_admin(vacante_id: UUID, datos: Motivo, cuenta: Cuenta = Depends(solo_admin), sesion: Session = Depends(obtener_sesion)):
    """Elimina la vacante y sus coincidencias. Para ocultarla sin borrar, mejor usar el estado 'retirada'."""
    adm_vacantes.eliminar(sesion, cuenta, vacante_id, datos.motivo)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/vacantes/{vacante_id}/candidatos")
def candidatos_de_vacante(
    vacante_id: UUID,
    minimo: float = Query(default=0, ge=0, le=100),
    limite: int = Query(default=50, ge=1, le=200),
    _: Cuenta = Depends(solo_admin),
    sesion: Session = Depends(obtener_sesion),
):
    """Estudiantes ordenados por coincidencia con la vacante."""
    return adm_vacantes.candidatos(sesion, vacante_id, minimo=minimo, limite=limite)
