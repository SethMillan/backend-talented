"""Nivel acreditado por cada curso externo.

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-06
"""
from pathlib import Path

from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None

SQL = Path(__file__).resolve().parent.parent / "sql" / "0008_nivel_cursos.sql"


def upgrade() -> None:
    op.get_bind().exec_driver_sql(SQL.read_text(encoding="utf-8"))


def downgrade() -> None:
    op.get_bind().exec_driver_sql(
        """DROP INDEX IF EXISTS aprendizaje.insignias_codigo_publicas_idx;
           DROP TRIGGER IF EXISTS cursos_actualizado_en ON aprendizaje.cursos;
           ALTER TABLE aprendizaje.cursos DROP COLUMN IF EXISTS actualizado_en, DROP COLUMN IF EXISTS nivel_acreditado;"""
    )
