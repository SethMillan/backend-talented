"""Piezas compartidas del panel de administración."""
from pydantic import BaseModel, Field

from app.core.cuenta import requerir_rol

solo_admin = requerir_rol("administrador")


class Motivo(BaseModel):
    motivo: str = Field(min_length=5, max_length=500, description="Queda en la bitácora de auditoría")
