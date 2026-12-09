"""Rutas de autoconocimiento (Big Five). Solo el propio estudiante ve sus resultados."""
from uuid import UUID

from fastapi import APIRouter, Depends, Response, status
from typing import Literal

from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from app.core.cuenta import Cuenta, requerir_rol
from app.core.db import obtener_sesion
from app.modulos.autoconocimiento import servicio

router = APIRouter(prefix="/autoconocimiento", tags=["autoconocimiento (Big Five)"])
solo_estudiante = requerir_rol("estudiante")


class Consentimiento(BaseModel):
    acepto: bool = Field(description="Acepto que Talented trate mis respuestas de personalidad como datos sensibles")


class Respuestas(BaseModel):
    respuestas: dict[int, int] = Field(description="{id del reactivo: 1 a 5} para los 50 reactivos",
                                       examples=[{str(i): 3 for i in range(1, 6)}])

    @field_validator("respuestas")
    @classmethod
    def entre_1_y_5(cls, v: dict[int, int]) -> dict[int, int]:
        malas = [k for k, valor in v.items() if not 1 <= valor <= 5]
        if malas:
            raise ValueError(f"Las respuestas van de 1 a 5 (revisa los reactivos {malas})")
        return v


@router.get("/estado")
def estado(cuenta: Cuenta = Depends(solo_estudiante), sesion: Session = Depends(obtener_sesion)):
    """Qué falta para poder contestar (fecha de nacimiento, consentimiento) y cuántas evaluaciones hay."""
    return servicio.estado(sesion, cuenta)


@router.post("/consentimiento")
def consentir(datos: Consentimiento, cuenta: Cuenta = Depends(solo_estudiante), sesion: Session = Depends(obtener_sesion)):
    """Consentimiento expreso para tratar datos sensibles (requisito de la ley de protección de datos)."""
    if not datos.acepto:
        return servicio.estado(sesion, cuenta)
    return servicio.dar_consentimiento(sesion, cuenta)


class ConsentimientoTutor(BaseModel):
    nombre_tutor: str = Field(min_length=5, max_length=200, description="Nombre completo de la madre, padre o tutor")
    parentesco: Literal["madre", "padre", "tutor_legal"]
    acepto: bool = Field(description="El tutor autoriza que el menor conteste el cuestionario")


@router.post("/consentimiento-tutor")
def consentir_tutor(datos: ConsentimientoTutor, cuenta: Cuenta = Depends(solo_estudiante), sesion: Session = Depends(obtener_sesion)):
    """Para menores de 18: la madre, padre o tutor autoriza el cuestionario (lo captura el estudiante con su tutor presente)."""
    if not datos.acepto:
        return servicio.estado(sesion, cuenta)
    return servicio.consentimiento_tutor(sesion, cuenta, datos.nombre_tutor, datos.parentesco)


@router.post("/consentimiento/revocar")
def revocar_consentimiento(cuenta: Cuenta = Depends(solo_estudiante), sesion: Session = Depends(obtener_sesion)):
    """Retira el consentimiento y borra todas las evaluaciones Big Five del estudiante."""
    return servicio.revocar(sesion, cuenta)


@router.get("/cuestionario")
def cuestionario(_: Cuenta = Depends(solo_estudiante)):
    """Las 50 afirmaciones del IPIP-50 con la escala de respuesta."""
    return servicio.cuestionario_publico()


@router.post("/evaluaciones", status_code=status.HTTP_201_CREATED)
def evaluar(datos: Respuestas, cuenta: Cuenta = Depends(solo_estudiante), sesion: Session = Depends(obtener_sesion)):
    """Califica las 50 respuestas y devuelve los cinco rasgos (0 a 100) con su interpretación."""
    return servicio.evaluar(sesion, cuenta, datos.respuestas)


@router.get("/evaluaciones")
def historial(cuenta: Cuenta = Depends(solo_estudiante), sesion: Session = Depends(obtener_sesion)):
    return servicio.listar(sesion, cuenta)


@router.get("/evaluaciones/{evaluacion_id}")
def ver_evaluacion(evaluacion_id: UUID, cuenta: Cuenta = Depends(solo_estudiante), sesion: Session = Depends(obtener_sesion)):
    """Resultados con interpretación y un aviso si las respuestas parecen poco cuidadosas."""
    return servicio.detalle(sesion, cuenta, evaluacion_id)


@router.delete("/evaluaciones/{evaluacion_id}", status_code=status.HTTP_204_NO_CONTENT)
def borrar_evaluacion(evaluacion_id: UUID, cuenta: Cuenta = Depends(solo_estudiante), sesion: Session = Depends(obtener_sesion)):
    """El estudiante puede borrar sus datos sensibles cuando quiera."""
    servicio.borrar(sesion, cuenta, evaluacion_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


class Compartir(BaseModel):
    compartir: bool = Field(description="true: las empresas ven solo el nivel (bajo, medio, alto) de cada rasgo; false: privada")


@router.patch("/evaluaciones/{evaluacion_id}/compartir")
def compartir_evaluacion(evaluacion_id: UUID, datos: Compartir, cuenta: Cuenta = Depends(solo_estudiante), sesion: Session = Depends(obtener_sesion)):
    """Solo una evaluación puede estar compartida. Las empresas nunca ven puntajes ni respuestas."""
    return servicio.compartir(sesion, cuenta, evaluacion_id, datos.compartir)
