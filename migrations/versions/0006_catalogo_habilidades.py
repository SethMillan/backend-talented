"""Catálogo base de habilidades e idiomas.

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-04
"""
from pathlib import Path

from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None

SQL = Path(__file__).resolve().parent.parent / "sql" / "0006_catalogo_habilidades.sql"


def upgrade() -> None:
    op.get_bind().exec_driver_sql(SQL.read_text(encoding="utf-8"))


def downgrade() -> None:
    op.get_bind().exec_driver_sql(
        """DROP INDEX IF EXISTS catalogo.habilidades_nombre_patron_idx;
           DROP INDEX IF EXISTS catalogo.habilidad_alias_patron_idx;
           DELETE FROM catalogo.habilidad_alias;
           DELETE FROM catalogo.habilidades;"""
    )
