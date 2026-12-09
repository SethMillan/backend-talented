"""Logo de las empresas.

Revision ID: 0012
Revises: 0011
Create Date: 2026-12-08
"""
from pathlib import Path

from alembic import op

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None

SQL = Path(__file__).resolve().parent.parent / "sql" / "0012_logo_empresas.sql"


def upgrade() -> None:
    op.get_bind().exec_driver_sql(SQL.read_text(encoding="utf-8"))


def downgrade() -> None:
    op.get_bind().exec_driver_sql("ALTER TABLE vacantes.empresas DROP COLUMN IF EXISTS logo_actualizado_en;")
