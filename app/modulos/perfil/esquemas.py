"""Modelos del módulo de perfil del estudiante."""
from datetime import date

from pydantic import BaseModel, Field

# Secciones que el estudiante puede mostrar u ocultar a las empresas (casillas de visibilidad).
# La fecha de nacimiento y el correo nunca se comparten con empresas.
SECCIONES = ("resumen", "datos_academicos", "estudios", "experiencias", "habilidades", "idiomas", "insignias")


class Visibilidad(BaseModel):
    resumen: bool = True
    datos_academicos: bool = True
    estudios: bool = True
    experiencias: bool = True
    habilidades: bool = True
    idiomas: bool = True
    insignias: bool = True


class CambiosPerfil(BaseModel):
    """Solo se actualizan los campos que se envían."""

    resumen: str | None = Field(default=None, max_length=2000)
    institucion: str | None = Field(default=None, min_length=2, max_length=200)
    carrera: str | None = Field(default=None, min_length=2, max_length=200)
    semestre: int | None = Field(default=None, ge=1, le=20)
    es_egresado: bool | None = None
    fecha_nacimiento: date | None = None
    datos_revisados: bool | None = Field(default=None, description="El estudiante confirma que revisó los datos extraídos del CV")
