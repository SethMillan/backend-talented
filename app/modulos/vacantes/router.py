"""Rutas de consulta de vacantes (estudiantes y cualquier cuenta registrada)."""
from uuid import UUID

from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.cuenta import Cuenta, obtener_cuenta
from app.core.db import obtener_sesion
from app.modulos.vacantes import consulta
from app.modulos.vacantes.esquemas import Modalidad, TipoVacante

router = APIRouter(prefix="/vacantes", tags=["vacantes"])


@router.get("")
def listar_vacantes(
    q: str | None = Query(default=None, max_length=100, description="Búsqueda en título y resumen"),
    estado_mx: str | None = Query(default=None, max_length=60, examples=["Michoacán"]),
    ciudad: str | None = Query(default=None, max_length=100, examples=["Morelia"]),
    modalidad: Modalidad | None = None,
    tipo: TipoVacante | None = Query(default=None, description="residencia, practicas o primer_empleo"),
    carrera: str | None = Query(default=None, max_length=100, description="Incluye las vacantes abiertas a cualquier carrera"),
    habilidad_id: UUID | None = None,
    empresa_id: UUID | None = None,
    ordenar: Literal["recientes", "coincidencia"] = Query(default="recientes", description="'coincidencia' solo para estudiantes"),
    minimo_coincidencia: float | None = Query(default=None, ge=0, le=100, description="Solo estudiantes: % mínimo"),
    pagina: int = Query(default=1, ge=1),
    por_pagina: int = Query(default=20, ge=1, le=50),
    cuenta: Cuenta = Depends(obtener_cuenta),
    sesion: Session = Depends(obtener_sesion),
):
    """Vacantes vigentes con filtros. Para estudiantes, cada vacante trae su % de `coincidencia` con su perfil."""
    return consulta.listar(
        sesion, q=q, estado_mx=estado_mx, ciudad=ciudad, modalidad=modalidad, tipo=tipo, carrera=carrera,
        habilidad_id=habilidad_id, empresa_id=empresa_id, pagina=pagina, por_pagina=por_pagina,
        estudiante_id=cuenta.id if cuenta.rol == "estudiante" else None, ordenar=ordenar, minimo_coincidencia=minimo_coincidencia,
    )


@router.get("/{vacante_id}")
def ver_vacante(vacante_id: UUID, _: Cuenta = Depends(obtener_cuenta), sesion: Session = Depends(obtener_sesion)):
    """Detalle con descripción, habilidades requeridas, empresa y enlace para aplicar (indica si es de LinkedIn)."""
    return consulta.detalle(sesion, vacante_id)
