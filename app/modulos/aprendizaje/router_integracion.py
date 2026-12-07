"""Rutas que usa el servicio externo de cursos con IA. Se autentican con X-API-Key, no con tokens de usuario."""
from fastapi import APIRouter, Depends, Path
from sqlalchemy.orm import Session

from app.core.db import obtener_sesion
from app.core.servicios import requerir_servicio_cursos
from app.modulos.aprendizaje import integracion
from app.modulos.aprendizaje.esquemas import CursoExterno, EmisionInsignia

router = APIRouter(prefix="/integraciones", tags=["integración · servicio de cursos"],
                   dependencies=[Depends(requerir_servicio_cursos)])


@router.put("/cursos/{id_externo}")
def registrar_curso(datos: CursoExterno, id_externo: str = Path(max_length=200), sesion: Session = Depends(obtener_sesion)):
    """Crea o actualiza un curso del servicio externo (idempotente por `id_externo`)."""
    return integracion.registrar_curso(sesion, id_externo, datos)


@router.post("/insignias")
def emitir_insignia(datos: EmisionInsignia, sesion: Session = Depends(obtener_sesion)):
    """Emite la insignia de un curso aprobado y agrega la habilidad al perfil del estudiante."""
    return integracion.emitir_insignia(sesion, datos)
