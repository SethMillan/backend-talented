"""Candidatos para la empresa: estudiantes que coinciden con sus vacantes, respetando lo que cada uno decidió mostrar.

- La empresa solo ve candidatos de sus propias vacantes.
- Se muestran nombre, coincidencia y las secciones del perfil que el estudiante dejó visibles (casillas de visibilidad).
- Nunca se muestran fecha de nacimiento ni puntajes del Big Five: del Big Five solo el nivel por rasgo,
  y solo si el estudiante compartió una evaluación. El correo solo si el estudiante activó «contacto».
- Se indica si el estudiante se postuló a la vacante y si la empresa ya lo invitó.
- El seguimiento (nuevo, guardado, descartado) es privado de la empresa.
"""
from typing import Literal
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.auditoria import registrar_evento
from app.core.cuenta import Cuenta
from app.modulos.perfil.esquemas import Visibilidad
from app.modulos.vacantes.empresa import empresa_de

EstadoSeguimiento = Literal["nuevo", "guardado", "descartado"]


def _vacantes_propias(sesion: Session, empresa_id: UUID, vacante_id: UUID | None) -> list[dict]:
    filas = sesion.execute(
        text("""select id, titulo, estado::text as estado from vacantes.vacantes
                where empresa_id = :e and (cast(:v as uuid) is null or id = :v) order by publicada_en desc"""),
        {"e": empresa_id, "v": vacante_id},
    ).mappings().all()
    if vacante_id and not filas:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No existe esa vacante en tu empresa")
    return [dict(f) for f in filas]


def _actualizar_coincidencias(sesion: Session, vacante_ids: list[UUID]) -> None:
    """Calcula la coincidencia de cada estudiante activo con las vacantes vigentes que no la tengan al día."""
    from app.modulos.matching.servicio import calcular_y_guardar

    if not vacante_ids:
        return
    estudiantes = sesion.execute(
        text("""select u.id from identidad.usuarios u join perfil.perfiles p on p.estudiante_id = u.id
                where u.rol = 'estudiante' and u.estado = 'activo'""")
    ).scalars().all()
    for uid in estudiantes:
        calcular_y_guardar(sesion, uid, vacante_ids)


def listar(sesion: Session, cuenta: Cuenta, *, vacante_id: UUID | None, estado: str | None,
           minimo: float, limite: int, postulados: bool = False) -> dict:
    empresa_id = empresa_de(sesion, cuenta)
    vacantes = _vacantes_propias(sesion, empresa_id, vacante_id)
    _actualizar_coincidencias(sesion, [v["id"] for v in vacantes if v["estado"] == "vigente"])
    ids = [v["id"] for v in vacantes]
    if not ids:
        return {"total": 0, "candidatos": [], "conteo": {"nuevo": 0, "guardado": 0, "descartado": 0, "postulados": 0}}
    filas = sesion.execute(
        text("""select u.id as estudiante_id, u.nombre, p.secciones_visibles,
                       e.carrera, e.institucion, e.semestre, e.es_egresado,
                       v.id as vacante_id, v.titulo as vacante, c.porcentaje, c.explicacion, c.calculada_en,
                       coalesce(s.estado::text, 'nuevo') as seguimiento,
                       (select count(*) from matching.gaps g where g.coincidencia_id = c.id) as brechas,
                       (select count(*) from aprendizaje.insignias i where i.usuario_id = u.id and i.publica) as insignias,
                       exists (select 1 from autoconocimiento.evaluaciones_big_five b
                               where b.usuario_id = u.id and not b.privada) as comparte_big_five,
                       pst.creada_en as postulado_en,
                       inv.creada_en as invitado_en
                from matching.coincidencias c
                join vacantes.vacantes v on v.id = c.vacante_id
                join perfil.perfiles p on p.id = c.perfil_id
                join perfil.estudiantes e on e.usuario_id = p.estudiante_id
                join identidad.usuarios u on u.id = e.usuario_id
                left join vacantes.seguimiento_candidatos s on s.vacante_id = v.id and s.estudiante_id = u.id
                left join vacantes.postulaciones pst on pst.vacante_id = v.id and pst.estudiante_id = u.id
                                                     and pst.estado = 'enviada'
                left join vacantes.invitaciones inv on inv.vacante_id = v.id and inv.estudiante_id = u.id
                where c.vacante_id = any(cast(:ids as uuid[])) and u.estado = 'activo'
                  and (c.porcentaje >= :min or pst.id is not null)
                order by (pst.id is not null) desc, c.porcentaje desc, u.nombre"""),
        {"ids": [str(i) for i in ids], "min": minimo},
    ).mappings().all()
    conteo = {"nuevo": 0, "guardado": 0, "descartado": 0, "postulados": 0}
    candidatos = []
    for f in filas:
        conteo[f["seguimiento"]] += 1
        if f["postulado_en"]:
            conteo["postulados"] += 1
        if estado and f["seguimiento"] != estado:
            continue
        if postulados and not f["postulado_en"]:
            continue
        vis = Visibilidad(**(f["secciones_visibles"] or {}))
        academicos = vis.datos_academicos
        candidatos.append({
            "estudiante_id": f["estudiante_id"], "nombre": f["nombre"],
            "carrera": f["carrera"] if academicos else None, "institucion": f["institucion"] if academicos else None,
            "semestre": f["semestre"] if academicos else None, "es_egresado": f["es_egresado"] if academicos else None,
            "vacante_id": f["vacante_id"], "vacante": f["vacante"], "porcentaje": float(f["porcentaje"]),
            "explicacion": f["explicacion"], "brechas": f["brechas"],
            "insignias": f["insignias"] if vis.insignias else None,
            "comparte_big_five": f["comparte_big_five"], "seguimiento": f["seguimiento"],
            "postulado_en": f["postulado_en"], "invitado_en": f["invitado_en"],
            "acepta_contacto": vis.contacto,
            "secciones_visibles": vis.model_dump(),
        })
    total = len(candidatos)
    return {"total": total, "candidatos": candidatos[:limite], "conteo": conteo}


def detalle(sesion: Session, cuenta: Cuenta, estudiante_id: UUID, vacante_id: UUID) -> dict:
    """Perfil del candidato filtrado por su visibilidad, con su coincidencia con la vacante."""
    from app.modulos.autoconocimiento.servicio import resumen_compartido
    from app.modulos.perfil.servicio import leer_perfil

    empresa_id = empresa_de(sesion, cuenta)
    _vacantes_propias(sesion, empresa_id, vacante_id)
    coincidencia = sesion.execute(
        text("""select c.id, c.porcentaje, c.explicacion, c.calculada_en, v.titulo as vacante,
                       coalesce(s.estado::text, 'nuevo') as seguimiento
                from matching.coincidencias c
                join perfil.perfiles p on p.id = c.perfil_id
                join identidad.usuarios u on u.id = p.estudiante_id
                join vacantes.vacantes v on v.id = c.vacante_id
                left join vacantes.seguimiento_candidatos s on s.vacante_id = v.id and s.estudiante_id = u.id
                where p.estudiante_id = :u and c.vacante_id = :v and u.estado = 'activo'"""),
        {"u": estudiante_id, "v": vacante_id},
    ).mappings().first()
    if coincidencia is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Ese estudiante no es candidato de tu vacante")

    perfil = leer_perfil(sesion, estudiante_id)
    vis = Visibilidad(**perfil["visibilidad"])
    brechas = sesion.execute(
        text("""select h.nombre, (g.evidencia::jsonb ->> 'obligatoria')::boolean as obligatoria
                from matching.gaps g join catalogo.habilidades h on h.id = g.habilidad_id
                where g.coincidencia_id = :c order by obligatoria desc, h.nombre"""),
        {"c": coincidencia["id"]},
    ).mappings().all()
    requeridas = sesion.execute(
        text("""select h.nombre from vacantes.vacante_habilidades vh join catalogo.habilidades h on h.id = vh.habilidad_id
                where vh.vacante_id = :v order by vh.obligatoria desc, h.nombre"""),
        {"v": vacante_id},
    ).scalars().all()
    con_brecha = {b["nombre"] for b in brechas}

    return {
        "estudiante_id": estudiante_id,
        "nombre": perfil["nombre"],
        "resumen": perfil["resumen"] if vis.resumen else None,
        "datos_academicos": {k: perfil[k] for k in ("institucion", "carrera", "semestre", "es_egresado")}
        if vis.datos_academicos else None,
        "estudios": perfil["estudios"] if vis.estudios else None,
        "experiencias": perfil["experiencias"] if vis.experiencias else None,
        "habilidades": [{"nombre": h["nombre"], "nivel_texto": h["nivel_texto"]} for h in perfil["habilidades"]]
        if vis.habilidades else None,
        "idiomas": [{"nombre": h["nombre"], "nivel_texto": h["nivel_texto"]} for h in perfil["idiomas"]]
        if vis.idiomas else None,
        # Solo insignias públicas, con su código para que la empresa pueda verificarlas
        "insignias": [{"habilidad": i["habilidad"], "curso": i["curso"], "resultado": i["resultado"],
                       "emitida_en": i["emitida_en"], "codigo_verificacion": i["codigo_verificacion"]}
                      for i in perfil["insignias"] if i["publica"]] if vis.insignias else None,
        "big_five": resumen_compartido(sesion, estudiante_id),
        "vacante_id": vacante_id,
        "vacante": coincidencia["vacante"],
        "coincidencia": {
            "porcentaje": float(coincidencia["porcentaje"]),
            "explicacion": coincidencia["explicacion"],
            "cumplidas": [n for n in requeridas if n not in con_brecha],
            "brechas": [dict(b) for b in brechas],
            "calculada_en": coincidencia["calculada_en"],
        },
        "seguimiento": coincidencia["seguimiento"],
        # Contacto: solo si el estudiante lo permitió en su visibilidad
        "acepta_contacto": vis.contacto,
        "correo": perfil["correo"] if vis.contacto else None,
        "postulacion": _una(sesion, """select estado::text as estado, creada_en, actualizada_en from vacantes.postulaciones
                                     where vacante_id = :v and estudiante_id = :u""", vacante_id, estudiante_id),
        "invitacion": _una(sesion, """select creada_en, vista_en from vacantes.invitaciones
                                    where vacante_id = :v and estudiante_id = :u""", vacante_id, estudiante_id),
    }


def _una(sesion: Session, sql: str, vacante_id: UUID, estudiante_id: UUID) -> dict | None:
    fila = sesion.execute(text(sql), {"v": vacante_id, "u": estudiante_id}).mappings().first()
    return dict(fila) if fila else None


def cambiar_seguimiento(sesion: Session, cuenta: Cuenta, estudiante_id: UUID, vacante_id: UUID,
                        estado: EstadoSeguimiento) -> dict:
    empresa_id = empresa_de(sesion, cuenta)
    _vacantes_propias(sesion, empresa_id, vacante_id)
    es_candidato = sesion.execute(
        text("""select 1 from matching.coincidencias c join perfil.perfiles p on p.id = c.perfil_id
                where p.estudiante_id = :u and c.vacante_id = :v"""),
        {"u": estudiante_id, "v": vacante_id},
    ).first()
    if es_candidato is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Ese estudiante no es candidato de tu vacante")
    sesion.execute(
        text("""insert into vacantes.seguimiento_candidatos (vacante_id, estudiante_id, estado, actualizado_por)
                values (:v, :u, cast(:e as vacantes.estado_seguimiento), :a)
                on conflict (vacante_id, estudiante_id)
                do update set estado = excluded.estado, actualizado_por = excluded.actualizado_por, actualizado_en = now()"""),
        {"v": vacante_id, "u": estudiante_id, "e": estado, "a": cuenta.id},
    )
    registrar_evento(sesion, actor_id=cuenta.id, actor_rol=cuenta.rol, accion="seguimiento_candidato",
                     entidad="vacante", entidad_id=vacante_id, detalle={"estudiante_id": str(estudiante_id), "estado": estado})
    sesion.commit()
    return {"estudiante_id": estudiante_id, "vacante_id": vacante_id, "seguimiento": estado}
