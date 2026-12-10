"""Rutas para que las empresas administren sus vacantes."""
from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.cuenta import Cuenta, requerir_rol
from app.core.db import obtener_sesion
from app.modulos.vacantes import empresa
from app.modulos.vacantes.esquemas import CambioEstado, VacanteEmpresa

router = APIRouter(prefix="/empresa/vacantes", tags=["empresa · vacantes"])
solo_reclutador = requerir_rol("reclutador")


@router.get("")
def mis_vacantes(cuenta: Cuenta = Depends(solo_reclutador), sesion: Session = Depends(obtener_sesion)):
    return empresa.listar_propias(sesion, cuenta)


@router.get("/{vacante_id}")
def ver_mi_vacante(vacante_id: UUID, cuenta: Cuenta = Depends(solo_reclutador), sesion: Session = Depends(obtener_sesion)):
    """Detalle de una vacante propia en cualquier estado (vigente, pausada, vencida o retirada), con sus habilidades."""
    return empresa.ver_propia(sesion, cuenta, vacante_id)


@router.post("", status_code=status.HTTP_201_CREATED)
def publicar_vacante(datos: VacanteEmpresa, cuenta: Cuenta = Depends(solo_reclutador), sesion: Session = Depends(obtener_sesion)):
    """Publica una vacante de la empresa. Si no se indica `vence_en`, vence en 60 días."""
    return empresa.publicar(sesion, cuenta, datos)


@router.put("/{vacante_id}")
def editar_vacante(vacante_id: UUID, datos: VacanteEmpresa, cuenta: Cuenta = Depends(solo_reclutador), sesion: Session = Depends(obtener_sesion)):
    return empresa.editar(sesion, cuenta, vacante_id, datos)


@router.patch("/{vacante_id}/estado")
def cambiar_estado_vacante(vacante_id: UUID, cambio: CambioEstado, cuenta: Cuenta = Depends(solo_reclutador), sesion: Session = Depends(obtener_sesion)):
    """Pausar (`pausada`), reanudar (`vigente`) o retirar (`retirada`, definitivo)."""
    return empresa.cambiar_estado(sesion, cuenta, vacante_id, cambio)
