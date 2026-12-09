"""Sector y tamaño de las empresas.

Revision ID: 0011
Revises: 0010
Create Date: 2026-12-08
"""
from pathlib import Path

from alembic import op

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None

SQL = Path(__file__).resolve().parent.parent / "sql" / "0011_sector_tamano_empresas.sql"


def upgrade() -> None:
    op.get_bind().exec_driver_sql(SQL.read_text(encoding="utf-8"))


def downgrade() -> None:
    op.get_bind().exec_driver_sql(
        """DROP INDEX IF EXISTS vacantes.empresas_sector_tamano_idx;
           ALTER TABLE vacantes.empresas DROP COLUMN IF EXISTS tamano, DROP COLUMN IF EXISTS sector;
           DROP TYPE IF EXISTS vacantes.tamano_empresa;
           DROP TYPE IF EXISTS vacantes.sector_empresa;"""
    )
