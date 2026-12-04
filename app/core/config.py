"""Configuración de la aplicación, leída de variables de entorno (.env)."""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Configuracion(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    nombre_app: str = "Talented API"
    entorno: str = "local"  # local | desarrollo | produccion
    database_url: str = "postgresql+psycopg://talented:talented_local@localhost:5432/talented"


@lru_cache
def obtener_configuracion() -> Configuracion:
    return Configuracion()
