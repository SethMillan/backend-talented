"""Modelos del módulo de empresas y reseñas."""
from typing import Literal

from pydantic import BaseModel, Field, HttpUrl

from app.modulos.empresas.opciones import Sector, Tamano


class PerfilEmpresa(BaseModel):
    nombre: str = Field(min_length=2, max_length=200)
    sitio_web: HttpUrl | None = None
    ubicacion: str | None = Field(default=None, max_length=200)
    descripcion: str | None = Field(default=None, max_length=2000)
    sector: Sector | None = None
    tamano: Tamano | None = Field(default=None, description="micro (1–10), pequena (11–50), mediana (51–250), grande (más de 250)")


class Resena(BaseModel):
    clima_laboral: int = Field(ge=1, le=5, description="Ambiente de trabajo")
    estabilidad: int = Field(ge=1, le=5, description="Estabilidad y cumplimiento de lo prometido")
    crecimiento: int = Field(ge=1, le=5, description="Aprendizaje y oportunidades de crecer")
    trato_proceso: int = Field(ge=1, le=5, description="Trato durante el proceso de selección o la residencia")
    comentario: str | None = Field(default=None, max_length=2000)


class Reporte(BaseModel):
    categoria: Literal["ofensiva", "falsa", "datos_personales", "spam", "otro"] = Field(
        description="ofensiva, falsa (información inventada), datos_personales (expone a alguien), spam u otro"
    )
    detalle: str = Field(min_length=10, max_length=500, description="Explica por qué la reportas")
