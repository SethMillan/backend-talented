"""Modelos del módulo de perfil del estudiante."""
from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, model_validator

# Secciones que el estudiante puede mostrar u ocultar a las empresas (casillas de visibilidad).
# La fecha de nacimiento nunca se comparte. El correo solo si el estudiante activa «contacto».
SECCIONES = ("resumen", "datos_academicos", "estudios", "experiencias", "habilidades", "idiomas", "insignias", "contacto")


class Visibilidad(BaseModel):
    resumen: bool = True
    datos_academicos: bool = True
    estudios: bool = True
    experiencias: bool = True
    habilidades: bool = True
    idiomas: bool = True
    insignias: bool = True
    # Apagado por defecto: con él, las empresas ven el correo e invitan a postularse.
    contacto: bool = False


class CambiosPerfil(BaseModel):
    """Solo se actualizan los campos que se envían."""

    resumen: str | None = Field(default=None, max_length=2000)
    institucion: str | None = Field(default=None, min_length=2, max_length=200)
    carrera: str | None = Field(default=None, min_length=2, max_length=200)
    semestre: int | None = Field(default=None, ge=1, le=20)
    es_egresado: bool | None = None
    fecha_nacimiento: date | None = None
    datos_revisados: bool | None = Field(default=None, description="El estudiante confirma que revisó los datos extraídos del CV")


class Estudio(BaseModel):
    institucion: str = Field(min_length=2, max_length=200, examples=["Instituto Tecnológico de Morelia"])
    titulo: str | None = Field(default=None, max_length=200, examples=["Ingeniería en Sistemas Computacionales"])
    nivel: Literal["bachillerato", "tsu", "licenciatura", "ingenieria", "maestria", "doctorado", "curso"] | None = None
    fecha_inicio: date | None = None
    fecha_fin: date | None = None
    en_curso: bool = False

    @model_validator(mode="after")
    def validar_fechas(self):
        if self.fecha_inicio and self.fecha_fin and self.fecha_fin < self.fecha_inicio:
            raise ValueError("La fecha de fin no puede ser anterior a la de inicio")
        if self.en_curso and self.fecha_fin:
            raise ValueError("Un estudio en curso no lleva fecha de fin")
        return self


class Experiencia(BaseModel):
    organizacion: str = Field(min_length=2, max_length=200, examples=["Acme Software"])
    puesto: str | None = Field(default=None, max_length=200, examples=["Residente de desarrollo"])
    tipo: Literal["empleo", "residencia", "practicas", "proyecto", "voluntariado"]
    descripcion: str | None = Field(default=None, max_length=2000)
    fecha_inicio: date | None = None
    fecha_fin: date | None = None

    @model_validator(mode="after")
    def validar_fechas(self):
        if self.fecha_inicio and self.fecha_fin and self.fecha_fin < self.fecha_inicio:
            raise ValueError("La fecha de fin no puede ser anterior a la de inicio")
        return self


# Idiomas: nivel MCER guardado como 1..6
NIVELES_MCER = {1: "A1", 2: "A2", 3: "B1", 4: "B2", 5: "C1", 6: "C2"}
# Otras habilidades: 1..5
NIVELES_HABILIDAD = {1: "básico", 2: "intermedio", 3: "avanzado", 4: "profesional", 5: "experto"}


class HabilidadPerfil(BaseModel):
    nivel: int | None = Field(
        default=None, ge=1, le=6,
        description="Idiomas: 1=A1 … 6=C2 (obligatorio). Otras habilidades: 1=básico … 5=experto (opcional).",
    )
    evidencia: str | None = Field(default=None, max_length=500, examples=["Proyecto de residencia con FastAPI"])
