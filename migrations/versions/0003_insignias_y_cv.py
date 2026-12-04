"""Insignias de cursos externos y CV adaptados.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-03
"""
from pathlib import Path

from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

SQL = Path(__file__).resolve().parent.parent / "sql" / "0003_insignias_y_cv.sql"


def upgrade() -> None:
    op.get_bind().exec_driver_sql(SQL.read_text(encoding="utf-8"))


def downgrade() -> None:
    op.get_bind().exec_driver_sql("DROP SCHEMA IF EXISTS cv CASCADE; DROP SCHEMA IF EXISTS aprendizaje CASCADE;")
