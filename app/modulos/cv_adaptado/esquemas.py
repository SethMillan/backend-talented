"""Estructura del contenido de un CV adaptado (se guarda como JSON en cv.cv_generados.contenido)."""
from datetime import date
from uuid import UUID

from pydantic import BaseModel, Field


class DatosPersonales(BaseModel):
    nombre: str | None = Field(default=None, max_length=200)
    correo: str | None = Field(default=None, max_length=200)
    ubicacion: str | None = Field(default=None, max_length=200)


class EntradaFormacion(BaseModel):
    institucion: str = Field(max_length=200)
    titulo: str | None = Field(default=None, max_length=200)
    periodo: str | None = Field(default=None, max_length=60)


class EntradaExperiencia(BaseModel):
    organizacion: str = Field(max_length=200)
    puesto: str | None = Field(default=None, max_length=200)
    tipo: str | None = Field(default=None, max_length=40)
    periodo: str | None = Field(default=None, max_length=60)
    descripcion: str | None = Field(default=None, max_length=2000)
    relevante: bool = False


class EntradaHabilidad(BaseModel):
    nombre: str = Field(max_length=100)
    nivel: str | None = Field(default=None, max_length=40)
    relevante: bool = False
    acreditada: bool = Field(default=False, description="Respaldada por una insignia")


class EntradaInsignia(BaseModel):
    habilidad: str = Field(max_length=100)
    curso: str | None = Field(default=None, max_length=200)
    resultado: float | None = Field(default=None, ge=0, le=100)
    fecha: date | None = None
    codigo_verificacion: str | None = Field(default=None, max_length=32, description="Solo si la insignia es pública")


class VacanteObjetivo(BaseModel):
    id: UUID
    titulo: str
    empresa: str | None = None


class ContenidoCV(BaseModel):
    datos: DatosPersonales = Field(default_factory=DatosPersonales)
    resumen: str | None = Field(default=None, max_length=1500)
    formacion: list[EntradaFormacion] = Field(default_factory=list, max_length=15)
    experiencia: list[EntradaExperiencia] = Field(default_factory=list, max_length=20)
    habilidades: list[EntradaHabilidad] = Field(default_factory=list, max_length=60)
    idiomas: list[EntradaHabilidad] = Field(default_factory=list, max_length=15)
    insignias: list[EntradaInsignia] = Field(default_factory=list, max_length=30)
    vacante: VacanteObjetivo | None = None


class SolicitudCV(BaseModel):
    vacante_id: UUID | None = Field(default=None, description="Si se indica, el CV prioriza lo que pide esa vacante")


class EdicionCV(BaseModel):
    contenido: ContenidoCV
