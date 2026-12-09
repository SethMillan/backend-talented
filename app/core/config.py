"""Configuración de la aplicación, leída de variables de entorno (.env)."""
from functools import lru_cache

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Configuracion(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    nombre_app: str = "Talented API"
    entorno: str = "local"  # local | desarrollo | produccion
    database_url: str = "postgresql+psycopg://talented:talented_local@localhost:5432/talented"
    # Base externa (por ejemplo, Neon). Si viene llena, se usa en lugar de database_url.
    # Acepta la cadena tal como la da Neon: postgresql://usuario:clave@host/neondb?sslmode=require
    database_url_externa: str | None = None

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

    # Importación de vacantes de bolsas de trabajo con API (llaves gratuitas)
    adzuna_app_id: str | None = None
    adzuna_app_key: str | None = None
    jooble_api_key: str | None = None
    jooble_url: str = "https://mx.jooble.org/api"  # cada llave de Jooble es de un país
    importacion_terminos: str = "practicante,becario,residencia profesional,trainee,junior"
    importacion_dias_vigencia: int = 30

    # URL pública de la API (se usa en enlaces que salen de la plataforma, p. ej. verificar una insignia desde un CV)
    url_publica_api: str = "http://localhost:8000"

    # Llave que usa el servicio externo de cursos con IA para llamar a /integraciones (encabezado X-API-Key)
    servicio_cursos_api_key: str | None = None

    # Modo desarrollo: permite emitir tokens de prueba firmados localmente (NUNCA en producción)
    auth_modo_dev: bool = False
    auth_secreto_dev: str = "solo-para-desarrollo-local-cambia-esta-cadena-larga"

    @model_validator(mode="after")
    def usar_base_externa(self):
        if self.database_url_externa and self.database_url_externa.strip():
            url = self.database_url_externa.strip()
            # SQLAlchemy necesita saber el controlador: postgresql:// -> postgresql+psycopg://
            for prefijo in ("postgresql://", "postgres://"):
                if url.startswith(prefijo):
                    url = "postgresql+psycopg://" + url[len(prefijo):]
            self.database_url = url
        return self


@lru_cache
def obtener_configuracion() -> Configuracion:
    return Configuracion()
