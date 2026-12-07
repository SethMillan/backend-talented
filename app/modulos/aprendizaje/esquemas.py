"""Contrato con el servicio externo de cursos (ver docs/INTEGRACION_CURSOS.md)."""
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator

from app.modulos.aprendizaje import videos


class Leccion(BaseModel):
    titulo: str = Field(min_length=2, max_length=200, examples=["¿Qué es un contenedor?"])
    video_url: str | None = Field(default=None, max_length=500, examples=["https://www.youtube.com/watch?v=dQw4w9WgXcQ"])
    duracion_min: int | None = Field(default=None, ge=1, le=600)

    _video = field_validator("video_url")(classmethod(lambda cls, v: videos.validar(v)))


class CursoExterno(BaseModel):
    titulo: str = Field(min_length=3, max_length=200, examples=["Fundamentos de Docker"])
    descripcion: str | None = Field(default=None, max_length=2000)
    habilidad_id: UUID | None = Field(default=None, description="Id del catálogo de Talented (GET /habilidades)")
    habilidad: str | None = Field(default=None, max_length=80, description="O el nombre/alias de la habilidad, p. ej. 'docker'")
    nivel_acreditado: int | None = Field(default=None, ge=1, le=6, description="Idiomas 1=A1 … 6=C2; otras 1=básico … 5=experto")
    calificacion_minima: float = Field(default=80, ge=0, le=100)
    generado_por_ia: bool = True
    estado: Literal["activo", "retirado"] = "activo"
    video_url: str | None = Field(default=None, max_length=500, description="Video principal: enlace https de YouTube o Vimeo")
    lecciones: list[Leccion] = Field(default_factory=list, max_length=50)

    _video = field_validator("video_url")(classmethod(lambda cls, v: videos.validar(v)))

    @model_validator(mode="after")
    def una_habilidad(self):
        if not self.habilidad_id and not self.habilidad:
            raise ValueError("Indica 'habilidad_id' o 'habilidad'")
        return self


class Estudiante(BaseModel):
    auth_user_id: UUID | None = Field(default=None, description="Id del usuario en Neon Auth (el 'sub' del token)")
    correo: EmailStr | None = None

    @model_validator(mode="after")
    def un_identificador(self):
        if not self.auth_user_id and not self.correo:
            raise ValueError("Indica 'auth_user_id' o 'correo' del estudiante")
        return self


class EmisionInsignia(BaseModel):
    curso_id_externo: str = Field(min_length=1, max_length=200)
    estudiante: Estudiante
    resultado: float = Field(ge=0, le=100, description="Calificación obtenida (0–100)")
    contenido_cubierto: str | None = Field(default=None, max_length=4000, description="Temas que cubrió el curso")
    aprobado_en: datetime | None = None
