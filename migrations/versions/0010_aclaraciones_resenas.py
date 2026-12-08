"""Aclaraciones en la moderación de reseñas.

Revision ID: 0010
Revises: 0009
Create Date: 2026-12-08
"""
from pathlib import Path

from alembic import op

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None

SQL = Path(__file__).resolve().parent.parent / "sql" / "0010_aclaraciones_resenas.sql"


def upgrade() -> None:
    op.get_bind().exec_driver_sql(SQL.read_text(encoding="utf-8"))


def downgrade() -> None:
    op.get_bind().exec_driver_sql(
        """ALTER TABLE reputacion.reportes_resena DROP COLUMN IF EXISTS aclaracion_respondida_en,
           DROP COLUMN IF EXISTS aclaracion_respuesta, DROP COLUMN IF EXISTS aclaracion_pregunta;"""
    )
