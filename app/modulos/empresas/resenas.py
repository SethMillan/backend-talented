"""Reseñas de empresas. Se muestran sin el nombre del autor para que los estudiantes puedan opinar con libertad."""
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.auditoria import registrar_evento
from app.core.cuenta import Cuenta
from app.modulos.empresas.esquemas import Resena

COLUMNAS = """r.id, r.empresa_id, emp.nombre as empresa, r.clima_laboral, r.estabilidad, r.crecimiento, r.trato_proceso,
    round((r.clima_laboral + r.estabilidad + r.crecimiento + r.trato_proceso) / 4.0, 2) as promedio,
    r.comentario, r.verificada, r.estado::text as estado, r.creado_en"""


def _limpio(comentario: str | None) -> str | None:
    return comentario.strip() or None if comentario else None


def _autor_anonimo(fila: dict) -> str:
    if fila.get("carrera"):
        return f"{'Egresado' if fila.get('es_egresado') else 'Estudiante'} de {fila['carrera']}"
    return "Estudiante"


def _formato(fila, usuario_id: UUID | None = None) -> dict:
    d = dict(fila)
    d["promedio"] = float(d["promedio"])
    d["autor"] = _autor_anonimo(d)
    d["es_mia"] = usuario_id is not None and d.pop("autor_id", None) == usuario_id
    for k in ("carrera", "es_egresado", "autor_id"):
        d.pop(k, None)
    return d


def crear(sesion: Session, cuenta: Cuenta, empresa_id: UUID, datos: Resena) -> dict:
    activa = sesion.execute(text("select estado::text from vacantes.empresas where id = :e"), {"e": empresa_id}).scalar_one_or_none()
    if activa != "activa":
        raise HTTPException(status.HTTP_404_NOT_FOUND, "La empresa no existe o no está activa")
    previa = sesion.execute(
        text("select estado::text from reputacion.resenas where empresa_id = :e and autor_id = :u"), {"e": empresa_id, "u": cuenta.id}
    ).scalar_one_or_none()
    if previa == "eliminada":
        raise HTTPException(status.HTTP_409_CONFLICT, "Tu reseña de esta empresa fue eliminada por moderación")
    if previa is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Ya reseñaste esta empresa; puedes editar tu reseña")
    try:
        rid = sesion.execute(
            text("""insert into reputacion.resenas (empresa_id, autor_id, clima_laboral, estabilidad, crecimiento, trato_proceso, comentario)
                    values (:e, :u, :c, :es, :cr, :t, :com) returning id"""),
            {"e": empresa_id, "u": cuenta.id, "c": datos.clima_laboral, "es": datos.estabilidad, "cr": datos.crecimiento,
             "t": datos.trato_proceso, "com": _limpio(datos.comentario)},
        ).scalar_one()
    except IntegrityError:  # dos envíos simultáneos
        sesion.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Ya reseñaste esta empresa; puedes editar tu reseña")
    registrar_evento(sesion, actor_id=cuenta.id, actor_rol=cuenta.rol, accion="crear_resena", entidad="resena", entidad_id=rid,
                     detalle={"empresa_id": str(empresa_id)})
    sesion.commit()
    return obtener_propia(sesion, cuenta, rid)


def _propia(sesion: Session, cuenta: Cuenta, resena_id: UUID) -> dict:
    fila = sesion.execute(
        text(f"""select {COLUMNAS}, r.autor_id, e.carrera, e.es_egresado from reputacion.resenas r
                 join vacantes.empresas emp on emp.id = r.empresa_id
                 left join perfil.estudiantes e on e.usuario_id = r.autor_id
                 where r.id = :id and r.autor_id = :u"""),
        {"id": resena_id, "u": cuenta.id},
    ).mappings().first()
    if fila is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No existe esa reseña en tu cuenta")
    return fila


def obtener_propia(sesion: Session, cuenta: Cuenta, resena_id: UUID) -> dict:
    return _formato(_propia(sesion, cuenta, resena_id), cuenta.id)


def editar(sesion: Session, cuenta: Cuenta, resena_id: UUID, datos: Resena) -> dict:
    actual = _propia(sesion, cuenta, resena_id)
    if actual["estado"] != "publicada":
        raise HTTPException(status.HTTP_409_CONFLICT, f"La reseña está {actual['estado']} y no se puede editar")
    sesion.execute(
        text("""update reputacion.resenas set clima_laboral = :c, estabilidad = :es, crecimiento = :cr, trato_proceso = :t,
                comentario = :com where id = :id"""),
        {"c": datos.clima_laboral, "es": datos.estabilidad, "cr": datos.crecimiento, "t": datos.trato_proceso,
         "com": _limpio(datos.comentario), "id": resena_id},
    )
    registrar_evento(sesion, actor_id=cuenta.id, actor_rol=cuenta.rol, accion="editar_resena", entidad="resena", entidad_id=resena_id)
    sesion.commit()
    return obtener_propia(sesion, cuenta, resena_id)


def borrar(sesion: Session, cuenta: Cuenta, resena_id: UUID) -> None:
    actual = _propia(sesion, cuenta, resena_id)
    if actual["estado"] == "eliminada":
        raise HTTPException(status.HTTP_409_CONFLICT, "La reseña ya fue eliminada por moderación")
    sesion.execute(text("delete from reputacion.resenas where id = :id"), {"id": resena_id})
    registrar_evento(sesion, actor_id=cuenta.id, actor_rol=cuenta.rol, accion="borrar_resena", entidad="resena", entidad_id=resena_id)
    sesion.commit()


def de_empresa(sesion: Session, cuenta: Cuenta, empresa_id: UUID, pagina: int, por_pagina: int) -> dict:
    total = sesion.execute(
        text("select count(*) from reputacion.resenas where empresa_id = :e and estado = 'publicada'"), {"e": empresa_id}
    ).scalar_one()
    filas = sesion.execute(
        text(f"""select {COLUMNAS}, r.autor_id, e.carrera, e.es_egresado from reputacion.resenas r
                 join vacantes.empresas emp on emp.id = r.empresa_id
                 left join perfil.estudiantes e on e.usuario_id = r.autor_id
                 where r.empresa_id = :e and r.estado = 'publicada'
                 order by r.creado_en desc limit :lim offset :off"""),
        {"e": empresa_id, "lim": por_pagina, "off": (pagina - 1) * por_pagina},
    ).mappings().all()
    return {"total": total, "pagina": pagina, "por_pagina": por_pagina, "resenas": [_formato(f, cuenta.id) for f in filas]}


def mias(sesion: Session, cuenta: Cuenta) -> list[dict]:
    filas = sesion.execute(
        text(f"""select {COLUMNAS}, r.autor_id, e.carrera, e.es_egresado from reputacion.resenas r
                 join vacantes.empresas emp on emp.id = r.empresa_id
                 left join perfil.estudiantes e on e.usuario_id = r.autor_id
                 where r.autor_id = :u order by r.creado_en desc"""),
        {"u": cuenta.id},
    ).mappings().all()
    return [_formato(f, cuenta.id) for f in filas]
