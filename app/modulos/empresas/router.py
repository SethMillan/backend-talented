"""Rutas de empresas: directorio público para cuentas registradas y edición de la empresa propia."""
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.cuenta import Cuenta, obtener_cuenta, requerir_rol
from app.core.db import obtener_sesion
from app.modulos.empresas import consulta, propia
from app.modulos.empresas.esquemas import PerfilEmpresa

router = APIRouter(tags=["empresas"])


@router.get("/empresas")
def listar_empresas(
    q: str | None = Query(default=None, max_length=100, description="Nombre de la empresa"),
    ubicacion: str | None = Query(default=None, max_length=100),
    con_vacantes: bool = Query(default=False, description="Solo empresas con vacantes vigentes"),
    ordenar: Literal["calificacion", "vacantes", "nombre"] = "calificacion",
    pagina: int = Query(default=1, ge=1),
    por_pagina: int = Query(default=20, ge=1, le=50),
    _: Cuenta = Depends(obtener_cuenta),
    sesion: Session = Depends(obtener_sesion),
):
    """Empresas activas con su calificación promedio, promedios por categoría y vacantes vigentes."""
    return consulta.listar(sesion, q=q, ubicacion=ubicacion, con_vacantes=con_vacantes, ordenar=ordenar,
                           pagina=pagina, por_pagina=por_pagina)


@router.get("/empresas/{empresa_id}")
def ver_empresa(empresa_id: UUID, _: Cuenta = Depends(obtener_cuenta), sesion: Session = Depends(obtener_sesion)):
    """Detalle de la empresa con sus promedios y sus vacantes vigentes."""
    return consulta.detalle(sesion, empresa_id)


@router.get("/empresa/perfil")
def mi_empresa(cuenta: Cuenta = Depends(requerir_rol("reclutador")), sesion: Session = Depends(obtener_sesion)):
    return propia.ver(sesion, cuenta)


@router.put("/empresa/perfil")
def editar_mi_empresa(datos: PerfilEmpresa, cuenta: Cuenta = Depends(requerir_rol("reclutador")), sesion: Session = Depends(obtener_sesion)):
    """Actualiza nombre, sitio web, ubicación y descripción de la empresa."""
    return propia.editar(sesion, cuenta, datos)
