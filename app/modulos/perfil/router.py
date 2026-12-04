"""Rutas del perfil del estudiante."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.cuenta import Cuenta, requerir_rol
from app.core.db import obtener_sesion
from app.modulos.perfil.esquemas import CambiosPerfil, Visibilidad
from app.modulos.perfil.servicio import actualizar_perfil, cambiar_visibilidad, leer_perfil

router = APIRouter(prefix="/perfil", tags=["perfil"])
solo_estudiante = requerir_rol("estudiante")


@router.get("")
def mi_perfil(cuenta: Cuenta = Depends(solo_estudiante), sesion: Session = Depends(obtener_sesion)):
    """Perfil completo del estudiante: datos académicos, estudios, experiencia, habilidades, idiomas y visibilidad."""
    return leer_perfil(sesion, cuenta.id)


@router.patch("")
def editar_perfil(cambios: CambiosPerfil, cuenta: Cuenta = Depends(solo_estudiante), sesion: Session = Depends(obtener_sesion)):
    """Edita resumen y datos académicos. Solo cambia los campos enviados."""
    return actualizar_perfil(sesion, cuenta, cambios)


@router.put("/visibilidad")
def editar_visibilidad(visibilidad: Visibilidad, cuenta: Cuenta = Depends(solo_estudiante), sesion: Session = Depends(obtener_sesion)):
    """Casillas de qué secciones del perfil pueden ver las empresas."""
    return cambiar_visibilidad(sesion, cuenta, visibilidad)
