"""Cursos del servicio externo vistos desde la administración: todos los estados y sus insignias emitidas."""
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.auditoria import registrar_evento
from app.core.cuenta import Cuenta
from app.modulos.aprendizaje.insignias import con_videos
from app.modulos.aprendizaje.integracion import COLUMNAS_CURSO


def listar(sesion: Session, *, estado: str | None, habilidad_id: UUID | None) -> list[dict]:
    cond, params = ["true"], {}
    if estado:
        cond.append("c.estado = cast(:e as aprendizaje.estado_curso)")
        params["e"] = estado
    if habilidad_id:
        cond.append("c.habilidad_id = :h")
        params["h"] = habilidad_id
    filas = sesion.execute(
        text(f"""select {COLUMNAS_CURSO},
                        (select count(*) from aprendizaje.insignias i where i.curso_id = c.id) as insignias_emitidas,
                        (select round(avg(i.resultado), 2) from aprendizaje.insignias i where i.curso_id = c.id) as resultado_promedio,
                        (select max(i.emitida_en) from aprendizaje.insignias i where i.curso_id = c.id) as ultima_insignia
                 from aprendizaje.cursos c join catalogo.habilidades h on h.id = c.habilidad_id
                 where {' and '.join(cond)} order by c.actualizado_en desc"""),
        params,
    ).mappings().all()
    resultado = []
    for f in filas:
        d = con_videos(dict(f))
        d["num_lecciones"] = len(d.pop("lecciones"))
        d["resultado_promedio"] = float(d["resultado_promedio"]) if d["resultado_promedio"] is not None else None
        resultado.append(d)
    return resultado


def cambiar_estado(sesion: Session, admin: Cuenta, curso_id: UUID, estado: str, motivo: str) -> dict:
    fila = sesion.execute(
        text("update aprendizaje.cursos set estado = cast(:e as aprendizaje.estado_curso) where id = :id returning id"),
        {"e": estado, "id": curso_id},
    ).first()
    if fila is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "El curso no existe")
    registrar_evento(sesion, actor_id=admin.id, actor_rol=admin.rol, accion="admin_retirar_curso" if estado == "retirado" else "admin_activar_curso",
                     entidad="curso", entidad_id=curso_id, motivo=motivo)
    sesion.commit()
    return next(c for c in listar(sesion, estado=None, habilidad_id=None) if c["id"] == curso_id)
