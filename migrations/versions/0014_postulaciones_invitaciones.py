"""Postulaciones de estudiantes e invitaciones de empresas.

Revision ID: 0014
Revises: 0013
Create Date: 2026-12-10
"""
from pathlib import Path

from alembic import op

revision = "0014"
down_revision = "0013"
branch_labels = None
depends_on = None

SQL = Path(__file__).resolve().parent.parent / "sql" / "0014_postulaciones_invitaciones.sql"


def upgrade() -> None:
    op.get_bind().exec_driver_sql(SQL.read_text(encoding="utf-8"))


def downgrade() -> None:
    op.get_bind().exec_driver_sql(
        "DROP TABLE IF EXISTS vacantes.invitaciones; DROP TABLE IF EXISTS vacantes.postulaciones;"
        " DROP TYPE IF EXISTS vacantes.estado_postulacion;"
    )
