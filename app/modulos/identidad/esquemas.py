"""Modelos de entrada y salida del módulo de identidad."""
from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, HttpUrl, model_validator

from app.modulos.empresas.opciones import Sector, Tamano


class DatosEstudiante(BaseModel):
    institucion: str = Field(min_length=2, max_length=200, examples=["Instituto Tecnológico de Morelia"])
    carrera: str = Field(min_length=2, max_length=200, examples=["Ingeniería en Sistemas Computacionales"])
    semestre: int | None = Field(default=None, ge=1, le=20)
    es_egresado: bool = False
    fecha_nacimiento: date | None = None


class DatosEmpresa(BaseModel):
    nombre: str = Field(min_length=2, max_length=200, examples=["Acme Software"])
    sitio_web: HttpUrl | None = None
    ubicacion: str | None = Field(default=None, max_length=200, examples=["Morelia, Michoacán"])
    descripcion: str | None = Field(default=None, max_length=2000)
    cargo: str | None = Field(default=None, max_length=120, examples=["Reclutadora"])
    sector: Sector | None = None
    tamano: Tamano | None = Field(default=None, description="micro (1–10), pequena (11–50), mediana (51–250), grande (más de 250)")


class SolicitudRegistro(BaseModel):
    tipo: Literal["estudiante", "empresa"]
    acepto_aviso_privacidad: bool
    proveedor_auth: Literal["google", "correo"] = "correo"
    nombre: str | None = Field(default=None, max_length=200, description="Si no se envía, se toma del token")
    estudiante: DatosEstudiante | None = None
    empresa: DatosEmpresa | None = None

    @model_validator(mode="after")
    def validar_tipo(self):
        if not self.acepto_aviso_privacidad:
            raise ValueError("Para registrarte debes aceptar el aviso de privacidad")
        if self.tipo == "estudiante":
            if self.estudiante is None:
                raise ValueError("Faltan los datos de 'estudiante'")
            if self.empresa is not None:
                raise ValueError("Un registro de estudiante no debe incluir el bloque 'empresa'")
        if self.tipo == "empresa":
            if self.empresa is None:
                raise ValueError("Faltan los datos de 'empresa'")
            if self.estudiante is not None:
                raise ValueError("Un registro de empresa no debe incluir el bloque 'estudiante'")
        return self
