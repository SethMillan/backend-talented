"""Subida, consulta y borrado del CV en PDF (tabla perfil.cv_archivos)."""
import hashlib
from uuid import UUID, uuid4

from fastapi import HTTPException, UploadFile, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core import almacen
from app.core.auditoria import registrar_evento
from app.core.config import obtener_configuracion
from app.core.cuenta import Cuenta
from app.modulos.perfil.servicio import obtener_perfil_id

COLUMNAS = "id, nombre_original, formato::text as formato, tamano_bytes, hash_sha256, es_actual, subido_en"


async def subir(sesion: Session, cuenta: Cuenta, archivo: UploadFile) -> dict:
    maximo = obtener_configuracion().cv_tamano_maximo
    contenido = await archivo.read(maximo + 1)
    if len(contenido) == 0:
        raise HTTPException(422, "El archivo está vacío")
    if len(contenido) > maximo:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "El CV no puede pesar más de 5 MB")
    # Se revisa la firma del archivo, no solo la extensión o el tipo que manda el navegador
    if not contenido.startswith(b"%PDF-"):
        raise HTTPException(415, "Solo se aceptan archivos PDF")

    pid = obtener_perfil_id(sesion, cuenta)
    cv_id = uuid4()
    storage_key = f"cv/{pid}/{cv_id}.pdf"
    nombre = (archivo.filename or "cv.pdf")[:200]

    almacen.guardar(storage_key, contenido)
    try:
        sesion.execute(text("update perfil.cv_archivos set es_actual = false where perfil_id = :p and es_actual"), {"p": pid})
        fila = sesion.execute(
            text(
                f"""insert into perfil.cv_archivos (id, perfil_id, storage_key, nombre_original, formato, tamano_bytes, hash_sha256)
                    values (:id, :p, :k, :n, 'pdf', :t, :h) returning {COLUMNAS}"""
            ),
            {"id": cv_id, "p": pid, "k": storage_key, "n": nombre, "t": len(contenido), "h": hashlib.sha256(contenido).hexdigest()},
        ).mappings().one()
        registrar_evento(sesion, actor_id=cuenta.id, actor_rol=cuenta.rol, accion="subir_cv", entidad="cv_archivo",
                         entidad_id=cv_id, detalle={"tamano_bytes": len(contenido)})
        sesion.commit()
    except Exception:
        sesion.rollback()
        almacen.borrar(storage_key)
        raise
    return dict(fila)


def listar(sesion: Session, cuenta: Cuenta) -> list[dict]:
    pid = obtener_perfil_id(sesion, cuenta)
    filas = sesion.execute(
        text(f"select {COLUMNAS} from perfil.cv_archivos where perfil_id = :p order by subido_en desc"), {"p": pid}
    ).mappings().all()
    return [dict(f) for f in filas]


def obtener(sesion: Session, cuenta: Cuenta, cv_id: UUID | None = None) -> dict:
    """Un CV del estudiante; sin id, el actual."""
    pid = obtener_perfil_id(sesion, cuenta)
    filtro = "id = :id" if cv_id else "es_actual"
    fila = sesion.execute(
        text(f"select {COLUMNAS}, storage_key from perfil.cv_archivos where perfil_id = :p and {filtro}"),
        {"p": pid, "id": cv_id},
    ).mappings().first()
    if fila is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No hay CV" if cv_id is None else "No existe ese CV en tu perfil")
    return dict(fila)


def borrar(sesion: Session, cuenta: Cuenta, cv_id: UUID) -> None:
    cv = obtener(sesion, cuenta, cv_id)
    sesion.execute(text("delete from perfil.cv_archivos where id = :id"), {"id": cv_id})
    registrar_evento(sesion, actor_id=cuenta.id, actor_rol=cuenta.rol, accion="borrar_cv", entidad="cv_archivo", entidad_id=cv_id)
    sesion.commit()
    almacen.borrar(cv["storage_key"])
