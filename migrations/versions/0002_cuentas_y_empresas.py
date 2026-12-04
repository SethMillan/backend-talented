"""Ajustes de cuentas, empresas y vacantes para las vistas del MVP.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-03
"""
from pathlib import Path

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

SQL = Path(__file__).resolve().parent.parent / "sql" / "0002_cuentas_y_empresas.sql"


def upgrade() -> None:
    op.get_bind().exec_driver_sql(SQL.read_text(encoding="utf-8"))


def downgrade() -> None:
    # Nota: Postgres no permite quitar un valor de un enum; 'pausada' se queda en estado_vacante.
    op.get_bind().exec_driver_sql(
        """
        ALTER TABLE vacantes.vacantes DROP COLUMN IF EXISTS publicada_por, DROP COLUMN IF EXISTS descripcion;
        DROP TABLE IF EXISTS vacantes.empresa_miembros;
        ALTER TABLE vacantes.empresas DROP COLUMN IF EXISTS ubicacion, DROP COLUMN IF EXISTS estado;
        DROP TYPE IF EXISTS vacantes.estado_empresa;
        DROP INDEX IF EXISTS identidad.usuarios_ultimo_acceso_idx;
        ALTER TABLE identidad.usuarios DROP COLUMN IF EXISTS ultimo_acceso_en,
          DROP COLUMN IF EXISTS proveedor_auth, DROP COLUMN IF EXISTS nombre;
        DROP TYPE IF EXISTS identidad.proveedor_auth;
        """
    )
