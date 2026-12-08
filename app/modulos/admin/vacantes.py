"""Revisión de vacantes por el administrador: ver todas, cambiar su estado, eliminarlas y ver candidatos."""
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.auditoria import registrar_evento
from app.core.cuenta import Cuenta
from app.modulos.vacantes.comun import COLUMNAS_VACANTE, FROM_VACANTE, habilidades_de


def listar(sesion: Session, *, estado: str | None, fuente: str | None, empresa_id: UUID | None, q: str | None,
           pagina: int, por_pagina: int) -> dict:
    cond, params = ["true"], {}
    if estado:
        cond.append("v.estado = cast(:estado as vacantes.estado_vacante)")
        params["estado"] = estado
    if fuente:
        cond.append("lower(f.nombre) = lower(:fuente)")
        params["fuente"] = fuente
    if empresa_id:
        cond.append("v.empresa_id = :emp")
        params["emp"] = empresa_id
    if q:
        cond.append("v.busqueda @@ websearch_to_tsquery('spanish', :q)")
        params["q"] = q
    where = " and ".join(cond)
    total = sesion.execute(text(f"select count(*) from {FROM_VACANTE} where {where}"), params).scalar_one()
    filas = sesion.execute(
        text(f"""select {COLUMNAS_VACANTE}, e.estado::text as estado_empresa,
                        (select count(*) from matching.coincidencias c where c.vacante_id = v.id) as coincidencias_calculadas
                 from {FROM_VACANTE} where {where} order by v.publicada_en desc limit :lim offset :off"""),
        {**params, "lim": por_pagina, "off": (pagina - 1) * por_pagina},
    ).mappings().all()
    return {"total": total, "pagina": pagina, "por_pagina": por_pagina,
            "vacantes": [{k: v for k, v in f.items() if k != "descripcion"} for f in filas]}


def detalle(sesion: Session, vacante_id: UUID) -> dict:
    fila = sesion.execute(
        text(f"""select {COLUMNAS_VACANTE}, v.id_externo, v.creado_en, v.actualizado_en,
                        e.sitio_web as empresa_sitio_web, e.ubicacion as empresa_ubicacion, e.estado::text as estado_empresa,
                        e.verificada as empresa_verificada, u.correo as publicada_por
                 from {FROM_VACANTE} left join identidad.usuarios u on u.id = v.publicada_por where v.id = :id"""),
        {"id": vacante_id},
    ).mappings().first()
    if fila is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "La vacante no existe")
    return {**dict(fila), "habilidades": habilidades_de(sesion, vacante_id)}


def cambiar_estado(sesion: Session, cuenta: Cuenta, vacante_id: UUID, estado: str, motivo: str) -> dict:
    antes = detalle(sesion, vacante_id)["estado"]
    # Al reactivar una vacante cuya fecha ya pasó, se le dan 30 días más para que vuelva a ser visible
    sesion.execute(
        text("""update vacantes.vacantes set estado = cast(:e as vacantes.estado_vacante),
                       vence_en = case when :e = 'vigente' and vence_en <= now() then now() + interval '30 days' else vence_en end
                where id = :id"""),
        {"e": estado, "id": vacante_id},
    )
    registrar_evento(sesion, actor_id=cuenta.id, actor_rol=cuenta.rol, accion=f"admin_vacante_{estado}", entidad="vacante",
                     entidad_id=vacante_id, motivo=motivo, detalle={"antes": antes})
    sesion.commit()
    return detalle(sesion, vacante_id)


def eliminar(sesion: Session, cuenta: Cuenta, vacante_id: UUID, motivo: str) -> None:
    v = detalle(sesion, vacante_id)
    sesion.execute(text("delete from vacantes.vacantes where id = :id"), {"id": vacante_id})
    # La bitácora guarda lo esencial de la vacante borrada
    registrar_evento(sesion, actor_id=cuenta.id, actor_rol=cuenta.rol, accion="admin_eliminar_vacante", entidad="vacante",
                     entidad_id=vacante_id, motivo=motivo,
                     detalle={"titulo": v["titulo"], "empresa": v["empresa"], "fuente": v["fuente"], "estado": v["estado"]})
    sesion.commit()


def candidatos(sesion: Session, vacante_id: UUID, *, minimo: float, limite: int) -> list[dict]:
    """Estudiantes activos ordenados por coincidencia con la vacante (se calcula para quien no la tenga al día)."""
    from app.modulos.matching.servicio import calcular_y_guardar

    detalle(sesion, vacante_id)
    estudiantes = sesion.execute(
        text("""select u.id from identidad.usuarios u join perfil.perfiles p on p.estudiante_id = u.id
                where u.rol = 'estudiante' and u.estado = 'activo'""")
    ).scalars().all()
    for uid in estudiantes:
        calcular_y_guardar(sesion, uid, [vacante_id])
    filas = sesion.execute(
        text("""select u.id as usuario_id, u.nombre, u.correo, e.carrera, e.institucion, e.semestre, e.es_egresado,
                       c.porcentaje, c.explicacion,
                       (select count(*) from matching.gaps g where g.coincidencia_id = c.id) as brechas,
                       (select count(*) from aprendizaje.insignias i where i.usuario_id = u.id) as insignias
                from matching.coincidencias c
                join perfil.perfiles p on p.id = c.perfil_id
                join perfil.estudiantes e on e.usuario_id = p.estudiante_id
                join identidad.usuarios u on u.id = e.usuario_id
                where c.vacante_id = :v and u.estado = 'activo' and c.porcentaje >= :min
                order by c.porcentaje desc, insignias desc limit :lim"""),
        {"v": vacante_id, "min": minimo, "lim": limite},
    ).mappings().all()
    return [{**dict(f), "porcentaje": float(f["porcentaje"])} for f in filas]
