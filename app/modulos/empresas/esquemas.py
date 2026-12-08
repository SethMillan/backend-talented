"""Modelos del módulo de empresas y reseñas."""
from pydantic import BaseModel, Field, HttpUrl


class PerfilEmpresa(BaseModel):
    nombre: str = Field(min_length=2, max_length=200)
    sitio_web: HttpUrl | None = None
    ubicacion: str | None = Field(default=None, max_length=200)
    descripcion: str | None = Field(default=None, max_length=2000)
