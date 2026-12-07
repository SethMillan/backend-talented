"""Rutas del CV adaptado (solo estudiantes)."""
from uuid import UUID

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.core import almacen
from app.core.cuenta import Cuenta, requerir_rol
from app.core.db import obtener_sesion
from app.modulos.cv_adaptado import servicio
from app.modulos.cv_adaptado.esquemas import EdicionCV, SolicitudCV

router = APIRouter(prefix="/cv-adaptados", tags=["CV adaptado"])
solo_estudiante = requerir_rol("estudiante")


@router.post("", status_code=status.HTTP_201_CREATED)
def generar_cv(solicitud: SolicitudCV, cuenta: Cuenta = Depends(solo_estudiante), sesion: Session = Depends(obtener_sesion)):
    """Genera un borrador con los datos del perfil y las insignias; con `vacante_id`, prioriza lo que pide la vacante."""
    return servicio.crear(sesion, cuenta, solicitud.vacante_id)


@router.get("")
def mis_cv(cuenta: Cuenta = Depends(solo_estudiante), sesion: Session = Depends(obtener_sesion)):
    return servicio.listar(sesion, cuenta)


@router.get("/{cv_id}")
def ver_cv(cv_id: UUID, cuenta: Cuenta = Depends(solo_estudiante), sesion: Session = Depends(obtener_sesion)):
    return servicio.obtener(sesion, cuenta, cv_id)


@router.put("/{cv_id}")
def editar_cv(cv_id: UUID, datos: EdicionCV, cuenta: Cuenta = Depends(solo_estudiante), sesion: Session = Depends(obtener_sesion)):
    """Reemplaza el contenido de un borrador (por ejemplo, para ajustar el resumen o quitar algo)."""
    return servicio.editar(sesion, cuenta, cv_id, datos.contenido)


@router.post("/{cv_id}/aprobar")
def aprobar_cv(cv_id: UUID, cuenta: Cuenta = Depends(solo_estudiante), sesion: Session = Depends(obtener_sesion)):
    """El estudiante confirma que el contenido es correcto; ya no se puede editar."""
    return servicio.aprobar(sesion, cuenta, cv_id)


@router.delete("/{cv_id}", status_code=status.HTTP_204_NO_CONTENT)
def borrar_cv(cv_id: UUID, cuenta: Cuenta = Depends(solo_estudiante), sesion: Session = Depends(obtener_sesion)):
    clave = servicio.borrar(sesion, cuenta, cv_id)
    if clave:
        almacen.borrar(clave)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{cv_id}/pdf", response_class=Response, responses={200: {"content": {"application/pdf": {}}}})
def descargar_pdf(cv_id: UUID, cuenta: Cuenta = Depends(solo_estudiante), sesion: Session = Depends(obtener_sesion)):
    """PDF del CV. Mientras sea borrador lleva la marca 'BORRADOR'."""
    contenido, nombre = servicio.pdf(sesion, cuenta, cv_id)
    return Response(contenido, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{nombre}"'})
