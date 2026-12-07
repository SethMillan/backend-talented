"""Autenticación de servicios externos (máquina a máquina) con una llave compartida."""
import hmac

from fastapi import Header, HTTPException, status

from app.core.config import obtener_configuracion


def requerir_servicio_cursos(x_api_key: str | None = Header(default=None, description="Llave del servicio de cursos")) -> str:
    esperada = obtener_configuracion().servicio_cursos_api_key
    if not esperada:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "La integración con el servicio de cursos no está configurada")
    # compare_digest evita filtrar la llave por diferencias de tiempo
    if not x_api_key or not hmac.compare_digest(x_api_key.encode(), esperada.encode()):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Llave de servicio inválida")
    return "servicio_cursos"
