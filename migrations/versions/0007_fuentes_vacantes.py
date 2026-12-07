"""Fuentes de vacantes (Talented, Adzuna, Jooble) y nombre normalizado de empresas.

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-06
"""
from pathlib import Path

from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None

SQL = Path(__file__).resolve().parent.parent / "sql" / "0007_fuentes_vacantes.sql"


def upgrade() -> None:
    op.get_bind().exec_driver_sql(SQL.read_text(encoding="utf-8"))


def downgrade() -> None:
    op.get_bind().exec_driver_sql(
        """DROP INDEX IF EXISTS vacantes.vacantes_publicada_idx;
           DROP INDEX IF EXISTS vacantes.empresas_nombre_normalizado_idx;
           ALTER TABLE vacantes.empresas DROP COLUMN IF EXISTS nombre_normalizado;
           DELETE FROM vacantes.fuentes WHERE nombre IN ('Talented', 'Adzuna', 'Jooble');
           ALTER TABLE vacantes.fuentes DROP CONSTRAINT IF EXISTS fuentes_nombre_unico;"""
    )
