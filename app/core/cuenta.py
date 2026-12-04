"""Cuenta actual: la identidad del token más su registro en identidad.usuarios.

Todos los módulos que necesitan a un usuario registrado dependen de `obtener_cuenta`
o de `requerir_rol(...)` en lugar de `obtener_identidad`.
"""
from dataclasses import dataclass
from uuid import UUID

from fastapi import Depends, HTTPException, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.db import obtener_sesion
from app.core.seguridad import Identidad, obtener_identidad


@dataclass(frozen=True)
class Cuenta:
    id: UUID
    auth_user_id: UUID
    correo: str
    nombre: str | None
    rol: str
    estado: str


def obtener_cuenta(
    identidad: Identidad = Depends(obtener_identidad),
    sesion: Session = Depends(obtener_sesion),
) -> Cuenta:
    """Exige una cuenta registrada y activa; actualiza el último acceso como máximo cada 5 minutos."""
    fila = sesion.execute(
        text(
            """select id, auth_user_id, correo, nombre, rol::text as rol, estado::text as estado
               from identidad.usuarios where auth_user_id = :id"""
        ),
        {"id": identidad.auth_user_id},
    ).mappings().first()
    if fila is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Primero completa tu registro en POST /registro")
    if fila["estado"] == "suspendido":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Tu cuenta está suspendida. Contacta al equipo de Talented")
    if fila["estado"] == "pendiente_borrado":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Tu cuenta está en proceso de eliminación")

    sesion.execute(
        text(
            """update identidad.usuarios set ultimo_acceso_en = now()
               where id = :id and (ultimo_acceso_en is null or ultimo_acceso_en < now() - interval '5 minutes')"""
        ),
        {"id": fila["id"]},
    )
    sesion.commit()
    return Cuenta(**fila)


def requerir_rol(*roles: str):
    """Dependencia que deja pasar solo a las cuentas con alguno de los roles indicados."""

    def _verificar(cuenta: Cuenta = Depends(obtener_cuenta)) -> Cuenta:
        if cuenta.rol not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "No tienes permiso para esta acción")
        return cuenta

    return _verificar
