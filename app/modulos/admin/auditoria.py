"""Consulta de la bitácora de auditoría (solo lectura: la tabla no permite editar ni borrar)."""
from datetime import datetime
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session


def listar(sesion: Session, *, accion: str | None, entidad: str | None, entidad_id: UUID | None, actor: str | None,
           desde: datetime | None, hasta: datetime | None, pagina: int, por_pagina: int) -> dict:
    cond, params = ["true"], {}
    if accion:
        # 'admin_' trae todas las acciones de administración; 'registro' solo esa
        cond.append("ev.accion like :accion")
        params["accion"] = f"{accion}%"
    if entidad:
        cond.append("ev.entidad = :entidad")
        params["entidad"] = entidad
    if entidad_id:
        cond.append("ev.entidad_id = :eid")
        params["eid"] = entidad_id
    if actor:
        cond.append("lower(u.correo) like :actor")
        params["actor"] = f"%{actor.lower()}%"
    if desde:
        cond.append("ev.creado_en >= :desde")
        params["desde"] = desde
    if hasta:
        cond.append("ev.creado_en < :hasta")
        params["hasta"] = hasta
    where = " and ".join(cond)
    base = "from auditoria.eventos_auditoria ev left join identidad.usuarios u on u.id = ev.actor_id"
    total = sesion.execute(text(f"select count(*) {base} where {where}"), params).scalar_one()
    filas = sesion.execute(
        text(f"""select ev.id, ev.creado_en, ev.accion, ev.entidad, ev.entidad_id, ev.motivo, ev.detalle,
                        ev.actor_rol::text as actor_rol, ev.actor_id, coalesce(u.correo, case when ev.actor_id is null
                          then 'sistema o servicio externo' else 'cuenta eliminada' end) as actor
                 {base} where {where} order by ev.id desc limit :lim offset :off"""),
        {**params, "lim": por_pagina, "off": (pagina - 1) * por_pagina},
    ).mappings().all()
    return {"total": total, "pagina": pagina, "por_pagina": por_pagina, "eventos": [dict(f) for f in filas]}


def acciones(sesion: Session) -> list[dict]:
    """Acciones registradas con cuántas veces ocurrieron (para los filtros del panel)."""
    filas = sesion.execute(
        text("""select accion, entidad, count(*) as veces, max(creado_en) as ultima
                from auditoria.eventos_auditoria group by accion, entidad order by veces desc""")
    ).mappings().all()
    return [dict(f) for f in filas]
