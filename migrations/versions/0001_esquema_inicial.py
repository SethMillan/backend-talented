"""Esquema inicial del MVP (el mismo que se aplicó en Neon).

Revision ID: 0001
Revises:
Create Date: 2026-12-03
"""
from pathlib import Path

from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

SQL = Path(__file__).resolve().parent.parent / "sql" / "0001_esquema_inicial.sql"
ESQUEMAS = ["auditoria", "ia", "matching", "vacantes", "catalogo", "perfil", "identidad"]


def upgrade() -> None:
    # exec_driver_sql permite varias sentencias y cuerpos de funciones con ';'
    op.get_bind().exec_driver_sql(SQL.read_text(encoding="utf-8"))


def downgrade() -> None:
    conexion = op.get_bind()
    for esquema in ESQUEMAS:
        conexion.exec_driver_sql(f"DROP SCHEMA IF EXISTS {esquema} CASCADE")
    conexion.exec_driver_sql("DROP FUNCTION IF EXISTS public.tocar_actualizado_en()")
