"""Moderación de reseñas reportadas: pedir aclaración al autor, mantener o eliminar."""
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.auditoria import registrar_evento
from app.core.cuenta import Cuenta

PENDIENTES = ("abierto", "aclaracion_solicitada")

REPORTES = """
  select rp.id, rp.estado::text as estado, rp.motivo, rp.creado_en, rp.resuelto_en, rp.resolucion,
         rp.aclaracion_pregunta, rp.aclaracion_respuesta, rp.aclaracion_respondida_en,
         quien.correo as reportado_por, quien.rol::text as rol_reportante,
         r.id as resena_id, r.estado::text as estado_resena, r.comentario,
         r.clima_laboral, r.estabilidad, r.crecimiento, r.trato_proceso, r.creado_en as resena_creada_en,
         autor.correo as autor_correo, autor.nombre as autor_nombre,
         e.id as empresa_id, e.nombre as empresa,
         (select count(*) from reputacion.reportes_resena x where x.resena_id = r.id and x.estado in ('abierto', 'aclaracion_solicitada'))
           as reportes_pendientes_de_la_resena
  from reputacion.reportes_resena rp
  join reputacion.resenas r on r.id = rp.resena_id
  join vacantes.empresas e on e.id = r.empresa_id
  left join identidad.usuarios autor on autor.id = r.autor_id
  left join identidad.usuarios quien on quien.id = rp.reportado_por
"""


def listar(sesion: Session, *, estado: str | None, pagina: int, por_pagina: int) -> dict:
    if estado:
        where, params = "rp.estado = cast(:e as reputacion.estado_reporte)", {"e": estado}
    else:
        where, params = "rp.estado in ('abierto', 'aclaracion_solicitada')", {}
    total = sesion.execute(text(f"select count(*) from ({REPORTES} where {where}) x"), params).scalar_one()
    # Primero las reseñas con más reportes y los reportes más antiguos
    filas = sesion.execute(
        text(f"{REPORTES} where {where} order by reportes_pendientes_de_la_resena desc, rp.creado_en limit :lim offset :off"),
        {**params, "lim": por_pagina, "off": (pagina - 1) * por_pagina},
    ).mappings().all()
    return {"total": total, "pagina": pagina, "por_pagina": por_pagina, "reportes": [dict(f) for f in filas]}


def _reporte(sesion: Session, reporte_id: UUID) -> dict:
    fila = sesion.execute(text(f"{REPORTES} where rp.id = :id"), {"id": reporte_id}).mappings().first()
    if fila is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "El reporte no existe")
    return dict(fila)


def decidir(sesion: Session, admin: Cuenta, reporte_id: UUID, accion: str, mensaje: str) -> dict:
    rep = _reporte(sesion, reporte_id)
    if rep["estado"] not in PENDIENTES:
        raise HTTPException(status.HTTP_409_CONFLICT, f"El reporte ya se resolvió ({rep['estado']})")

    if accion == "pedir_aclaracion":
        if rep["estado"] == "aclaracion_solicitada" and not rep["aclaracion_respuesta"]:
            raise HTTPException(status.HTTP_409_CONFLICT, "Ya se pidió una aclaración y el autor aún no responde")
        sesion.execute(
            text("""update reputacion.reportes_resena set estado = 'aclaracion_solicitada', aclaracion_pregunta = :m,
                    aclaracion_respuesta = null, aclaracion_respondida_en = null where id = :id"""),
            {"m": mensaje, "id": reporte_id},
        )
    else:
        # Mantener o eliminar resuelve todos los reportes pendientes de esa reseña con la misma decisión
        estado_reporte = "mantenida" if accion == "mantener" else "eliminada"
        sesion.execute(
            text("""update reputacion.reportes_resena set estado = cast(:e as reputacion.estado_reporte), resolucion = :m,
                    resuelto_por = :a, resuelto_en = now()
                    where resena_id = :r and estado in ('abierto', 'aclaracion_solicitada')"""),
            {"e": estado_reporte, "m": mensaje, "a": admin.id, "r": rep["resena_id"]},
        )
        if accion == "eliminar":
            sesion.execute(text("update reputacion.resenas set estado = 'eliminada' where id = :r"), {"r": rep["resena_id"]})
    registrar_evento(sesion, actor_id=admin.id, actor_rol=admin.rol, accion=f"moderacion_{accion}", entidad="resena",
                     entidad_id=rep["resena_id"], motivo=mensaje, detalle={"reporte_id": str(reporte_id)})
    sesion.commit()
    return _reporte(sesion, reporte_id)


# ----- Lado del autor de la reseña -----
def aclaraciones_pendientes(sesion: Session, autor: Cuenta) -> list[dict]:
    filas = sesion.execute(
        text("""select rp.id as reporte_id, r.id as resena_id, e.nombre as empresa, r.comentario, rp.aclaracion_pregunta,
                       rp.aclaracion_respuesta, rp.creado_en
                from reputacion.reportes_resena rp join reputacion.resenas r on r.id = rp.resena_id
                join vacantes.empresas e on e.id = r.empresa_id
                where r.autor_id = :u and rp.estado = 'aclaracion_solicitada' order by rp.creado_en"""),
        {"u": autor.id},
    ).mappings().all()
    # El autor ve la pregunta del moderador, no quién reportó ni el motivo exacto
    return [dict(f) for f in filas]


def responder_aclaracion(sesion: Session, autor: Cuenta, reporte_id: UUID, respuesta: str) -> dict:
    fila = sesion.execute(
        text("""update reputacion.reportes_resena rp set aclaracion_respuesta = :t, aclaracion_respondida_en = now()
                from reputacion.resenas r
                where rp.id = :id and rp.resena_id = r.id and r.autor_id = :u and rp.estado = 'aclaracion_solicitada'
                returning rp.id"""),
        {"t": respuesta.strip(), "id": reporte_id, "u": autor.id},
    ).first()
    if fila is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No hay una aclaración pendiente con ese id en tus reseñas")
    registrar_evento(sesion, actor_id=autor.id, actor_rol=autor.rol, accion="responder_aclaracion", entidad="reporte_resena", entidad_id=reporte_id)
    sesion.commit()
    return next(a for a in aclaraciones_pendientes(sesion, autor) if a["reporte_id"] == reporte_id)
