"""Modelos del módulo de vacantes."""
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

Modalidad = Literal["presencial", "remoto", "hibrido"]
TipoVacante = Literal["residencia", "practicas", "primer_empleo"]


class HabilidadRequerida(BaseModel):
    habilidad_id: UUID
    obligatoria: bool = True
    nivel_minimo: int | None = Field(default=None, ge=1, le=6, description="Idiomas: 1=A1 … 6=C2. Otras: 1=básico … 5=experto")
    peso: int = Field(default=3, ge=1, le=5, description="Importancia para el cálculo de coincidencia")


class VacanteEmpresa(BaseModel):
    titulo: str = Field(min_length=3, max_length=200, examples=["Residente de desarrollo backend"])
    resumen: str | None = Field(default=None, max_length=500)
    descripcion: str | None = Field(default=None, max_length=8000)
    enlace_aplicar: str = Field(max_length=500, examples=["https://acme.com/empleos/123", "mailto:rh@acme.com"])
    estado_mx: str | None = Field(default=None, max_length=60, examples=["Michoacán"])
    ciudad: str | None = Field(default=None, max_length=100, examples=["Morelia"])
    modalidad: Modalidad
    tipo: TipoVacante
    carreras: list[str] = Field(default_factory=list, max_length=20, examples=[["Ingeniería en Sistemas Computacionales"]])
    vence_en: datetime | None = None
    habilidades: list[HabilidadRequerida] = Field(default_factory=list, max_length=30)

    @field_validator("enlace_aplicar")
    @classmethod
    def validar_enlace(cls, v: str) -> str:
        if not (v.startswith("https://") or v.startswith("http://") or v.startswith("mailto:")):
            raise ValueError("El enlace para aplicar debe empezar con https://, http:// o mailto:")
        return v


class CambioEstado(BaseModel):
    estado: Literal["vigente", "pausada", "retirada"]
