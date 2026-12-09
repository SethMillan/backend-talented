"""Configuración de la aplicación, leída de variables de entorno (.env)."""
from functools import lru_cache
from urllib.parse import quote

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Configuracion(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    nombre_app: str = "Talented API"
    entorno: str = "local"  # local | desarrollo | produccion
    # Base de datos. Si DATABASE_URL tiene valor (por ejemplo, la cadena de Neon), se usa esa.
    # Si está vacía, se arma la conexión al Postgres de Docker con las variables POSTGRES_*.
    # Acepta la cadena tal como la da Neon: postgresql://usuario:clave@host/neondb?sslmode=require
    database_url: str | None = None
    database_url_externa: str | None = None  # nombre anterior; se sigue aceptando
    postgres_user: str = "talented"
    postgres_password: str = "talented_local"
    postgres_db: str = "talented"
    postgres_host: str = "localhost"  # dentro de Docker Compose es "db"
    postgres_port: int = 5432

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
    def resolver_base_de_datos(self):
        url = next((u.strip() for u in (self.database_url, self.database_url_externa) if u and u.strip()), None)
        if url is None:
            # Sin base externa: el Postgres local (en Docker, el servicio db)
            usuario, clave = quote(self.postgres_user, safe=""), quote(self.postgres_password, safe="")
            url = f"postgresql+psycopg://{usuario}:{clave}@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        # SQLAlchemy necesita saber el controlador: postgresql:// -> postgresql+psycopg://
        for prefijo in ("postgresql://", "postgres://"):
            if url.startswith(prefijo):
                url = "postgresql+psycopg://" + url[len(prefijo):]
        self.database_url = url
        return self

    @property
    def servidor_base_de_datos(self) -> str:
        """Host y base, sin usuario ni contraseña (para mostrarlo en /salud)."""
        from sqlalchemy.engine import make_url

        u = make_url(self.database_url)
        return f"{u.host}/{u.database}"


@lru_cache
def obtener_configuracion() -> Configuracion:
    return Configuracion()
