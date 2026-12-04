"""Rutas de identidad: quién soy y tokens de prueba en desarrollo."""
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, EmailStr
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import obtener_configuracion
from app.core.cuenta import Cuenta, obtener_cuenta
from app.core.db import obtener_sesion
from app.core.seguridad import Identidad, emitir_token_dev, obtener_identidad
from app.modulos.identidad.esquemas import SolicitudRegistro
from app.modulos.identidad.servicio import registrar_cuenta

router = APIRouter(tags=["identidad"])


@router.get("/yo")
def yo(identidad: Identidad = Depends(obtener_identidad), sesion: Session = Depends(obtener_sesion)):
    """Devuelve la identidad del token y, si ya se registró, su cuenta en Talented."""
    cuenta = sesion.execute(
        text("select id, correo, nombre, rol, estado from identidad.usuarios where auth_user_id = :id"),
        {"id": identidad.auth_user_id},
    ).mappings().first()
    return {
        "token": {
            "auth_user_id": str(identidad.auth_user_id),
            "correo": identidad.correo,
            "nombre": identidad.nombre,
            "origen": identidad.origen,
        },
        "registrado": cuenta is not None,
        "cuenta": dict(cuenta) if cuenta else None,
    }


@router.post("/registro", status_code=status.HTTP_201_CREATED)
def registro(
    datos: SolicitudRegistro,
    identidad: Identidad = Depends(obtener_identidad),
    sesion: Session = Depends(obtener_sesion),
):
    """Primer paso después de iniciar sesión con Neon Auth: crea la cuenta como estudiante o empresa."""
    return registrar_cuenta(sesion, identidad, datos)


@router.get("/cuenta")
def cuenta_actual(cuenta: Cuenta = Depends(obtener_cuenta)):
    """Cuenta registrada y activa. Responde 403 si no hay registro o si está suspendida."""
    return {
        "id": str(cuenta.id),
        "correo": cuenta.correo,
        "nombre": cuenta.nombre,
        "rol": cuenta.rol,
        "estado": cuenta.estado,
    }


class SolicitudTokenDev(BaseModel):
    correo: EmailStr
    nombre: str = "Usuario de prueba"


@router.post("/auth/dev/token", summary="Emitir token de prueba (solo desarrollo)")
def token_dev(solicitud: SolicitudTokenDev):
    if not obtener_configuracion().auth_modo_dev:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No disponible")
    return {"access_token": emitir_token_dev(solicitud.correo, solicitud.nombre), "token_type": "bearer"}
