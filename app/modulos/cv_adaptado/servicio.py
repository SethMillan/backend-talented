"""Guarda, edita y aprueba los CV adaptados (cv.cv_generados)."""
import json
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core import almacen
from app.core.auditoria import registrar_evento
from app.core.cuenta import Cuenta
from app.modulos.cv_adaptado import generador
from app.modulos.cv_adaptado.pdf import generar_pdf
from app.modulos.cv_adaptado.esquemas import ContenidoCV
from app.modulos.perfil.servicio import obtener_perfil_id

COLUMNAS = """g.id, g.vacante_id, v.titulo as vacante, g.version, g.formato::text as formato, g.estado::text as estado,
    g.creado_en, g.aprobado_en, g.storage_key is not null as tiene_pdf"""


def _json(contenido: dict) -> str:
    # Valida la forma y convierte fechas/uuid a texto
    return ContenidoCV.model_validate(contenido).model_dump_json()


def crear(sesion: Session, cuenta: Cuenta, vacante_id: UUID | None) -> dict:
    pid = obtener_perfil_id(sesion, cuenta)
    contenido = generador.generar(sesion, cuenta.id, vacante_id)
    version = sesion.execute(
        text("select coalesce(max(version), 0) + 1 from cv.cv_generados where perfil_id = :p and vacante_id is not distinct from :v"),
        {"p": pid, "v": vacante_id},
    ).scalar_one()
    cid = sesion.execute(
        text("""insert into cv.cv_generados (perfil_id, vacante_id, version, contenido)
                values (:p, :v, :ver, cast(:c as jsonb)) returning id"""),
        {"p": pid, "v": vacante_id, "ver": version, "c": _json(contenido)},
    ).scalar_one()
    registrar_evento(sesion, actor_id=cuenta.id, actor_rol=cuenta.rol, accion="generar_cv_adaptado", entidad="cv_generado",
                     entidad_id=cid, detalle={"vacante_id": str(vacante_id) if vacante_id else None, "version": version})
    sesion.commit()
    return obtener(sesion, cuenta, cid)


def _propio(sesion: Session, cuenta: Cuenta, cv_id: UUID) -> dict:
    fila = sesion.execute(
        text(f"""select {COLUMNAS}, g.contenido, g.storage_key from cv.cv_generados g
                 join perfil.perfiles p on p.id = g.perfil_id left join vacantes.vacantes v on v.id = g.vacante_id
                 where g.id = :id and p.estudiante_id = :u"""),
        {"id": cv_id, "u": cuenta.id},
    ).mappings().first()
    if fila is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No existe ese CV adaptado en tu cuenta")
    return dict(fila)


def obtener(sesion: Session, cuenta: Cuenta, cv_id: UUID) -> dict:
    datos = _propio(sesion, cuenta, cv_id)
    datos.pop("storage_key")
    return datos


def listar(sesion: Session, cuenta: Cuenta) -> list[dict]:
    filas = sesion.execute(
        text(f"""select {COLUMNAS} from cv.cv_generados g join perfil.perfiles p on p.id = g.perfil_id
                 left join vacantes.vacantes v on v.id = g.vacante_id
                 where p.estudiante_id = :u order by g.creado_en desc"""),
        {"u": cuenta.id},
    ).mappings().all()
    return [dict(f) for f in filas]


def editar(sesion: Session, cuenta: Cuenta, cv_id: UUID, contenido: ContenidoCV) -> dict:
    actual = _propio(sesion, cuenta, cv_id)
    if actual["estado"] != "borrador":
        raise HTTPException(status.HTTP_409_CONFLICT, "Solo se puede editar un CV en borrador; genera una versión nueva")
    sesion.execute(text("update cv.cv_generados set contenido = cast(:c as jsonb) where id = :id"),
                   {"c": contenido.model_dump_json(), "id": cv_id})
    registrar_evento(sesion, actor_id=cuenta.id, actor_rol=cuenta.rol, accion="editar_cv_adaptado", entidad="cv_generado", entidad_id=cv_id)
    sesion.commit()
    return obtener(sesion, cuenta, cv_id)


def aprobar(sesion: Session, cuenta: Cuenta, cv_id: UUID) -> dict:
    actual = _propio(sesion, cuenta, cv_id)
    if actual["estado"] != "borrador":
        raise HTTPException(status.HTTP_409_CONFLICT, f"El CV ya está {actual['estado']}")
    sesion.execute(text("update cv.cv_generados set estado = 'aprobado', aprobado_en = now() where id = :id"), {"id": cv_id})
    registrar_evento(sesion, actor_id=cuenta.id, actor_rol=cuenta.rol, accion="aprobar_cv_adaptado", entidad="cv_generado", entidad_id=cv_id)
    sesion.commit()
    return obtener(sesion, cuenta, cv_id)


def borrar(sesion: Session, cuenta: Cuenta, cv_id: UUID) -> str | None:
    actual = _propio(sesion, cuenta, cv_id)
    sesion.execute(text("delete from cv.cv_generados where id = :id"), {"id": cv_id})
    registrar_evento(sesion, actor_id=cuenta.id, actor_rol=cuenta.rol, accion="borrar_cv_adaptado", entidad="cv_generado", entidad_id=cv_id)
    sesion.commit()
    return actual["storage_key"]


def pdf(sesion: Session, cuenta: Cuenta, cv_id: UUID) -> tuple[bytes, str]:
    """PDF del CV. Los borradores se generan al vuelo con marca de agua; los aprobados se guardan una vez y se reutilizan."""
    cv = _propio(sesion, cuenta, cv_id)
    nombre = f"CV-{(cv['contenido'].get('datos') or {}).get('nombre') or 'Talented'}-v{cv['version']}.pdf".replace(" ", "_")
    if cv["estado"] == "aprobado" and cv["storage_key"]:
        try:
            return almacen.ruta(cv["storage_key"]).read_bytes(), nombre
        except FileNotFoundError:
            pass  # si el archivo se perdió, se vuelve a generar
    contenido = generar_pdf(cv["contenido"], borrador=cv["estado"] != "aprobado")
    if cv["estado"] == "aprobado":
        clave = f"cv-adaptado/{cv_id}.pdf"
        almacen.guardar(clave, contenido)
        sesion.execute(text("update cv.cv_generados set storage_key = :k where id = :id"), {"k": clave, "id": cv_id})
        sesion.commit()
    return contenido, nombre
