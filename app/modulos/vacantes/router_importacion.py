"""Importación manual de vacantes desde el panel de administración."""
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.cuenta import Cuenta, requerir_rol
from app.core.db import obtener_sesion
from app.modulos.vacantes.importadores.servicio import NombreFuente, importar

router = APIRouter(prefix="/admin/importaciones", tags=["administración · importaciones"])


class SolicitudImportacion(BaseModel):
    terminos: list[str] | None = Field(default=None, max_length=10, description="Si se omite, usa IMPORTACION_TERMINOS del .env")
    paginas: int = Field(default=1, ge=1, le=5)


@router.post("/{fuente}")
def importar_fuente(
    fuente: NombreFuente,
    solicitud: SolicitudImportacion | None = None,
    cuenta: Cuenta = Depends(requerir_rol("administrador")),
    sesion: Session = Depends(obtener_sesion),
):
    """Trae vacantes de la fuente, descarta las que no son para estudiantes y marca como vencidas las que ya pasaron."""
    s = solicitud or SolicitudImportacion()
    return importar(sesion, fuente, terminos=s.terminos, paginas=s.paginas, actor_id=cuenta.id, actor_rol=cuenta.rol)
