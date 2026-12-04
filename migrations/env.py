"""Entorno de Alembic: usa la misma DATABASE_URL que la API."""
from alembic import context
from sqlalchemy import engine_from_config, pool

from app.core.config import obtener_configuracion

config = context.config
config.set_main_option("sqlalchemy.url", obtener_configuracion().database_url)

# Las migraciones se escriben en SQL explícito, por eso no hay metadata de modelos.
target_metadata = None


def correr_offline() -> None:
    context.configure(url=config.get_main_option("sqlalchemy.url"), literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()


def correr_online() -> None:
    motor = engine_from_config(config.get_section(config.config_ini_section), prefix="sqlalchemy.", poolclass=pool.NullPool)
    with motor.connect() as conexion:
        context.configure(connection=conexion, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    correr_offline()
else:
    correr_online()
