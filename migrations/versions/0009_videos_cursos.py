"""Video principal y lecciones de los cursos.

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-06
"""
from pathlib import Path

from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None

SQL = Path(__file__).resolve().parent.parent / "sql" / "0009_videos_cursos.sql"


def upgrade() -> None:
    op.get_bind().exec_driver_sql(SQL.read_text(encoding="utf-8"))


def downgrade() -> None:
    op.get_bind().exec_driver_sql("ALTER TABLE aprendizaje.cursos DROP COLUMN IF EXISTS lecciones, DROP COLUMN IF EXISTS video_url;")
