"""Rutas de insignias y cursos para estudiantes, y verificación pública."""
from uuid import UUID

from fastapi import APIRouter, Depends, Path
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.cuenta import Cuenta, obtener_cuenta, requerir_rol
from app.core.db import obtener_sesion
from app.modulos.aprendizaje import insignias

router = APIRouter(tags=["insignias y cursos"])
solo_estudiante = requerir_rol("estudiante")


@router.get("/insignias")
def mis_insignias(cuenta: Cuenta = Depends(solo_estudiante), sesion: Session = Depends(obtener_sesion)):
    """Insignias del estudiante: habilidad, curso, resultado, fecha y código de verificación."""
    return insignias.de_usuario(sesion, cuenta.id)


class Publicacion(BaseModel):
    publica: bool


@router.patch("/insignias/{insignia_id}")
def publicar_insignia(insignia_id: UUID, datos: Publicacion, cuenta: Cuenta = Depends(solo_estudiante), sesion: Session = Depends(obtener_sesion)):
    """Hace pública (o privada) una insignia; solo las públicas se pueden verificar por código."""
    return insignias.cambiar_publica(sesion, cuenta, insignia_id, datos.publica)


@router.get("/insignias/verificar/{codigo}")
def verificar_insignia(codigo: str = Path(min_length=8, max_length=32), sesion: Session = Depends(obtener_sesion)):
    """Público, sin sesión: confirma que una insignia existe y es válida."""
    return insignias.verificar(sesion, codigo)


@router.get("/cursos")
def listar_cursos(habilidad_id: UUID | None = None, _: Cuenta = Depends(obtener_cuenta), sesion: Session = Depends(obtener_sesion)):
    """Cursos activos del servicio de cursos con IA, opcionalmente de una habilidad."""
    return insignias.cursos(sesion, habilidad_id)


@router.get("/cursos/{id_externo}")
def ver_curso(id_externo: str = Path(max_length=200), _: Cuenta = Depends(obtener_cuenta), sesion: Session = Depends(obtener_sesion)):
    """Curso con su video principal y lecciones; cada video trae `embed_url` para incrustarlo en el front."""
    return insignias.curso(sesion, id_externo)
