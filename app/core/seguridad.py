"""Validación de tokens JWT.

- En producción el token lo emite Neon Auth y se valida con sus llaves públicas (JWKS).
- En local, con AUTH_MODO_DEV=true, también se aceptan tokens HS256 firmados con AUTH_SECRETO_DEV,
  para probar la API sin frontend.
"""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from uuid import UUID, NAMESPACE_URL, uuid5

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import obtener_configuracion

ALGORITMOS_NEON = ["EdDSA", "ES256", "RS256"]
esquema_bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class Identidad:
    """Quién hace la petición, según el token."""
    auth_user_id: UUID
    correo: str | None
    nombre: str | None
    origen: str  # "neon" | "dev"


@lru_cache
def _cliente_jwks(url: str) -> jwt.PyJWKClient:
    return jwt.PyJWKClient(url, cache_keys=True, lifespan=3600)


def _no_autorizado(detalle: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detalle,
        headers={"WWW-Authenticate": "Bearer"},
    )


def verificar_token(token: str) -> Identidad:
    config = obtener_configuracion()
    try:
        algoritmo = jwt.get_unverified_header(token).get("alg")
    except jwt.PyJWTError:
        raise _no_autorizado("Token mal formado")

    try:
        if algoritmo == "HS256":
            if not config.auth_modo_dev:
                raise _no_autorizado("Los tokens de desarrollo están desactivados")
            datos = jwt.decode(token, config.auth_secreto_dev, algorithms=["HS256"], options={"verify_aud": False})
            origen = "dev"
        else:
            if not config.auth_jwks_url:
                raise _no_autorizado("La API no tiene configurado AUTH_JWKS_URL")
            llave = _cliente_jwks(config.auth_jwks_url).get_signing_key_from_jwt(token)
            datos = jwt.decode(
                token,
                llave.key,
                algorithms=ALGORITMOS_NEON,
                issuer=config.auth_emisor or None,
                audience=config.auth_audiencia or None,
                options={"verify_aud": bool(config.auth_audiencia), "verify_iss": bool(config.auth_emisor)},
            )
            origen = "neon"
    except jwt.ExpiredSignatureError:
        raise _no_autorizado("El token expiró")
    except jwt.PyJWTError:
        raise _no_autorizado("Token inválido")

    try:
        auth_user_id = UUID(str(datos["sub"]))
    except (KeyError, ValueError):
        raise _no_autorizado("El token no trae un 'sub' válido")

    return Identidad(auth_user_id=auth_user_id, correo=datos.get("email"), nombre=datos.get("name"), origen=origen)


def obtener_identidad(credenciales: HTTPAuthorizationCredentials | None = Depends(esquema_bearer)) -> Identidad:
    """Dependencia de FastAPI para rutas protegidas."""
    if credenciales is None:
        raise _no_autorizado("Falta el encabezado Authorization: Bearer <token>")
    return verificar_token(credenciales.credentials)


def emitir_token_dev(correo: str, nombre: str, horas: int = 8) -> str:
    """Crea un token de prueba. El 'sub' se deriva del correo para que siempre sea el mismo usuario."""
    config = obtener_configuracion()
    ahora = datetime.now(timezone.utc)
    datos = {
        "sub": str(uuid5(NAMESPACE_URL, f"talented-dev:{correo.lower()}")),
        "email": correo.lower(),
        "name": nombre,
        "iat": ahora,
        "exp": ahora + timedelta(hours=horas),
    }
    return jwt.encode(datos, config.auth_secreto_dev, algorithm="HS256")
