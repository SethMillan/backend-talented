"""Logo de la empresa: subirlo, quitarlo y servirlo."""
from uuid import UUID

from fastapi import HTTPException, UploadFile, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core import almacen
from app.core.auditoria import registrar_evento
from app.core.cuenta import Cuenta
from app.core.imagenes import preparar_logo
from app.modulos.vacantes.empresa import empresa_de

TAMANO_MAXIMO = 1024 * 1024  # 1 MB


def clave(empresa_id: UUID) -> str:
    return f"logos/{empresa_id}.webp"


def url(empresa_id, actualizado_en) -> str | None:
    """Ruta pública del logo; el parámetro v cambia al subir uno nuevo para que el navegador no use el viejo."""
    return f"/empresas/{empresa_id}/logo?v={int(actualizado_en.timestamp())}" if actualizado_en else None


async def subir(sesion: Session, cuenta: Cuenta, archivo: UploadFile) -> dict:
    eid = empresa_de(sesion, cuenta)
    contenido = await archivo.read(TAMANO_MAXIMO + 1)
    if not contenido:
        raise HTTPException(422, "El archivo está vacío")
    if len(contenido) > TAMANO_MAXIMO:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "El logo no puede pesar más de 1 MB")
    imagen = preparar_logo(contenido)
    almacen.guardar(clave(eid), imagen)
    fecha = sesion.execute(
        text("update vacantes.empresas set logo_actualizado_en = now() where id = :id returning logo_actualizado_en"), {"id": eid}
    ).scalar_one()
    registrar_evento(sesion, actor_id=cuenta.id, actor_rol=cuenta.rol, accion="subir_logo", entidad="empresa", entidad_id=eid,
                     detalle={"bytes_original": len(contenido), "bytes_guardado": len(imagen)})
    sesion.commit()
    return {"logo_url": url(eid, fecha), "bytes": len(imagen), "formato": "webp", "lado_px": 256}


def quitar(sesion: Session, cuenta: Cuenta) -> None:
    eid = empresa_de(sesion, cuenta)
    sesion.execute(text("update vacantes.empresas set logo_actualizado_en = null where id = :id"), {"id": eid})
    registrar_evento(sesion, actor_id=cuenta.id, actor_rol=cuenta.rol, accion="quitar_logo", entidad="empresa", entidad_id=eid)
    sesion.commit()
    almacen.borrar(clave(eid))


def archivo(sesion: Session, empresa_id: UUID) -> bytes:
    tiene = sesion.execute(
        text("select logo_actualizado_en is not null from vacantes.empresas where id = :id and estado = 'activa'"), {"id": empresa_id}
    ).scalar_one_or_none()
    if not tiene:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "La empresa no tiene logo")
    try:
        return almacen.ruta(clave(empresa_id)).read_bytes()
    except FileNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "La empresa no tiene logo")
