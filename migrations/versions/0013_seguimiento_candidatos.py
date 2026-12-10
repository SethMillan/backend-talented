"""Seguimiento de candidatos (nuevo, guardado, descartado) por vacante.

Revision ID: 0013
Revises: 0012
Create Date: 2026-12-09
"""
from pathlib import Path

from alembic import op

revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None

SQL = Path(__file__).resolve().parent.parent / "sql" / "0013_seguimiento_candidatos.sql"


def upgrade() -> None:
    op.get_bind().exec_driver_sql(SQL.read_text(encoding="utf-8"))


def downgrade() -> None:
    op.get_bind().exec_driver_sql(
        "DROP TABLE IF EXISTS vacantes.seguimiento_candidatos; DROP TYPE IF EXISTS vacantes.estado_seguimiento;"
    )
