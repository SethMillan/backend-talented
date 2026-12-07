"""Configuración de la aplicación, leída de variables de entorno (.env)."""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Configuracion(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    nombre_app: str = "Talented API"
    entorno: str = "local"  # local | desarrollo | produccion
    database_url: str = "postgresql+psycopg://talented:talented_local@localhost:5432/talented"

    # Autenticación con Neon Auth (Better Auth): la API solo valida el JWT con las llaves públicas
    auth_jwks_url: str | None = None
    auth_emisor: str | None = None        # "iss" esperado; vacío = no se valida
    auth_audiencia: str | None = None     # "aud" esperado; vacío = no se valida

    # Versión vigente del aviso de privacidad (se guarda en cada consentimiento, RNF-10)
    aviso_privacidad_version: str = "2026-11"

    # Carpeta donde se guardan los archivos subidos (CV). En Docker es un volumen.
    # Más adelante se puede cambiar por un bucket (Neon Storage / S3) sin tocar los módulos.
    almacen_dir: str = "/srv/almacen"
    cv_tamano_maximo: int = 5 * 1024 * 1024  # 5 MB, igual que el CHECK de perfil.cv_archivos

    # Modo desarrollo: permite emitir tokens de prueba firmados localmente (NUNCA en producción)
    auth_modo_dev: bool = False
    auth_secreto_dev: str = "solo-para-desarrollo-local-cambia-esta-cadena-larga"


@lru_cache
def obtener_configuracion() -> Configuracion:
    return Configuracion()
