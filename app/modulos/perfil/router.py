"""Rutas del perfil del estudiante."""
from uuid import UUID

from fastapi import APIRouter, Depends, File, Response, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.cuenta import Cuenta, requerir_rol
from app.core.db import obtener_sesion
from app.core import almacen
from app.modulos.perfil import cv, habilidades, procesar_cv, secciones
from app.modulos.perfil.esquemas import CambiosPerfil, Estudio, Experiencia, HabilidadPerfil, Visibilidad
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


# ----- Estudios -----
@router.post("/estudios", status_code=status.HTTP_201_CREATED)
def agregar_estudio(datos: Estudio, cuenta: Cuenta = Depends(solo_estudiante), sesion: Session = Depends(obtener_sesion)):
    return secciones.agregar(sesion, cuenta, "estudio", datos.model_dump())


@router.put("/estudios/{estudio_id}")
def editar_estudio(estudio_id: UUID, datos: Estudio, cuenta: Cuenta = Depends(solo_estudiante), sesion: Session = Depends(obtener_sesion)):
    return secciones.editar(sesion, cuenta, "estudio", estudio_id, datos.model_dump())


@router.delete("/estudios/{estudio_id}", status_code=status.HTTP_204_NO_CONTENT)
def borrar_estudio(estudio_id: UUID, cuenta: Cuenta = Depends(solo_estudiante), sesion: Session = Depends(obtener_sesion)):
    secciones.borrar(sesion, cuenta, "estudio", estudio_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ----- Experiencias -----
@router.post("/experiencias", status_code=status.HTTP_201_CREATED)
def agregar_experiencia(datos: Experiencia, cuenta: Cuenta = Depends(solo_estudiante), sesion: Session = Depends(obtener_sesion)):
    return secciones.agregar(sesion, cuenta, "experiencia", datos.model_dump())


@router.put("/experiencias/{experiencia_id}")
def editar_experiencia(experiencia_id: UUID, datos: Experiencia, cuenta: Cuenta = Depends(solo_estudiante), sesion: Session = Depends(obtener_sesion)):
    return secciones.editar(sesion, cuenta, "experiencia", experiencia_id, datos.model_dump())


@router.delete("/experiencias/{experiencia_id}", status_code=status.HTTP_204_NO_CONTENT)
def borrar_experiencia(experiencia_id: UUID, cuenta: Cuenta = Depends(solo_estudiante), sesion: Session = Depends(obtener_sesion)):
    secciones.borrar(sesion, cuenta, "experiencia", experiencia_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ----- Habilidades e idiomas -----
@router.put("/habilidades/{habilidad_id}")
def asignar_habilidad(habilidad_id: UUID, datos: HabilidadPerfil, cuenta: Cuenta = Depends(solo_estudiante), sesion: Session = Depends(obtener_sesion)):
    """Agrega o actualiza una habilidad del catálogo en el perfil (los idiomas requieren nivel MCER 1–6)."""
    return habilidades.asignar(sesion, cuenta, habilidad_id, datos)


@router.delete("/habilidades/{habilidad_id}", status_code=status.HTTP_204_NO_CONTENT)
def quitar_habilidad(habilidad_id: UUID, cuenta: Cuenta = Depends(solo_estudiante), sesion: Session = Depends(obtener_sesion)):
    habilidades.quitar(sesion, cuenta, habilidad_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ----- CV en PDF -----
@router.post("/cv", status_code=status.HTTP_201_CREATED)
async def subir_cv(
    archivo: UploadFile = File(description="CV en PDF, máximo 5 MB"),
    cuenta: Cuenta = Depends(solo_estudiante),
    sesion: Session = Depends(obtener_sesion),
):
    """Sube un CV; queda como el actual y los anteriores se conservan como historial."""
    return await cv.subir(sesion, cuenta, archivo)


@router.post("/cv/procesar")
def procesar_cv_actual(cuenta: Cuenta = Depends(solo_estudiante), sesion: Session = Depends(obtener_sesion)):
    """Lee el CV actual y llena el perfil con lo que encuentre (origen 'extraido_cv') para que el estudiante lo revise."""
    return procesar_cv.procesar(sesion, cuenta)


@router.get("/cv")
def listar_cv(cuenta: Cuenta = Depends(solo_estudiante), sesion: Session = Depends(obtener_sesion)):
    return cv.listar(sesion, cuenta)


@router.get("/cv/{cv_id}/archivo")
def descargar_cv(cv_id: UUID, cuenta: Cuenta = Depends(solo_estudiante), sesion: Session = Depends(obtener_sesion)):
    datos = cv.obtener(sesion, cuenta, cv_id)
    return FileResponse(almacen.ruta(datos["storage_key"]), media_type="application/pdf", filename=datos["nombre_original"])


@router.delete("/cv/{cv_id}", status_code=status.HTTP_204_NO_CONTENT)
def borrar_cv(cv_id: UUID, cuenta: Cuenta = Depends(solo_estudiante), sesion: Session = Depends(obtener_sesion)):
    cv.borrar(sesion, cuenta, cv_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
