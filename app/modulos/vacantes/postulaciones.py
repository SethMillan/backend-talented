"""Postulaciones de estudiantes e invitaciones de empresas.

- Postular: el estudiante registra que aplicó; la oferta se completa en el enlace de la vacante.
  Solo a vacantes vigentes. Puede retirar su postulación y volver a postularse.
- Invitar: la empresa invita a un candidato de su vacante a postularse. Solo si el estudiante activó
  «contacto» en su visibilidad (con eso también ve su correo). Una invitación por vacante y estudiante.
"""
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.auditoria import registrar_evento
from app.core.cuenta import Cuenta
from app.modulos.perfil.esquemas import Visibilidad
from app.modulos.vacantes.empresa import empresa_de


# ----- Estudiante -----

def estado(sesion: Session, cuenta: Cuenta, vacante_id: UUID) -> dict:
    """Postulación e invitación del estudiante para una vacante (cada una puede ser null)."""
    post = sesion.execute(
        text("""select estado::text as estado, creada_en, actualizada_en from vacantes.postulaciones
                where vacante_id = :v and estudiante_id = :u"""),
        {"v": vacante_id, "u": cuenta.id},
    ).mappings().first()
    inv = sesion.execute(
        text("""select i.id, i.mensaje, i.creada_en, i.vista_en, e.nombre as empresa
                from vacantes.invitaciones i join vacantes.empresas e on e.id = i.empresa_id
                where i.vacante_id = :v and i.estudiante_id = :u"""),
        {"v": vacante_id, "u": cuenta.id},
    ).mappings().first()
    return {"postulacion": dict(post) if post else None, "invitacion": dict(inv) if inv else None}


def postular(sesion: Session, cuenta: Cuenta, vacante_id: UUID) -> dict:
    vacante = sesion.execute(
        text("select estado::text as estado, enlace_aplicar from vacantes.vacantes where id = :v"), {"v": vacante_id}
    ).mappings().first()
    if vacante is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No existe esa vacante")
    if vacante["estado"] != "vigente":
        raise HTTPException(status.HTTP_409_CONFLICT, "Esta vacante ya no recibe postulaciones")
    fila = sesion.execute(
        text("""insert into vacantes.postulaciones (vacante_id, estudiante_id) values (:v, :u)
                on conflict (vacante_id, estudiante_id)
                do update set estado = 'enviada', actualizada_en = now()
                returning estado::text as estado, creada_en, actualizada_en"""),
        {"v": vacante_id, "u": cuenta.id},
    ).mappings().one()
    registrar_evento(sesion, actor_id=cuenta.id, actor_rol=cuenta.rol, accion="postular",
                     entidad="vacante", entidad_id=vacante_id)
    sesion.commit()
    return {**dict(fila), "enlace_aplicar": vacante["enlace_aplicar"]}


def retirar(sesion: Session, cuenta: Cuenta, vacante_id: UUID) -> dict:
    fila = sesion.execute(
        text("""update vacantes.postulaciones set estado = 'retirada', actualizada_en = now()
                where vacante_id = :v and estudiante_id = :u
                returning estado::text as estado, creada_en, actualizada_en"""),
        {"v": vacante_id, "u": cuenta.id},
    ).mappings().first()
    if fila is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No te has postulado a esta vacante")
    registrar_evento(sesion, actor_id=cuenta.id, actor_rol=cuenta.rol, accion="retirar_postulacion",
                     entidad="vacante", entidad_id=vacante_id)
    sesion.commit()
    return dict(fila)


def mis_postulaciones(sesion: Session, cuenta: Cuenta) -> list[dict]:
    filas = sesion.execute(
        text("""select v.id as vacante_id, v.titulo, v.estado::text as estado_vacante, v.modalidad::text as modalidad,
                       v.ciudad, v.vence_en, e.nombre as empresa,
                       pst.estado::text as estado, pst.creada_en, pst.actualizada_en,
                       (select c.porcentaje from matching.coincidencias c join perfil.perfiles p on p.id = c.perfil_id
                        where c.vacante_id = v.id and p.estudiante_id = :u) as porcentaje
                from vacantes.postulaciones pst
                join vacantes.vacantes v on v.id = pst.vacante_id
                join vacantes.empresas e on e.id = v.empresa_id
                where pst.estudiante_id = :u
                order by pst.actualizada_en desc"""),
        {"u": cuenta.id},
    ).mappings().all()
    return [{**dict(f), "porcentaje": float(f["porcentaje"]) if f["porcentaje"] is not None else None} for f in filas]


def mis_invitaciones(sesion: Session, cuenta: Cuenta) -> list[dict]:
    filas = sesion.execute(
        text("""select i.id, i.mensaje, i.creada_en, i.vista_en,
                       v.id as vacante_id, v.titulo, v.estado::text as estado_vacante, e.nombre as empresa,
                       exists (select 1 from vacantes.postulaciones p where p.vacante_id = v.id
                               and p.estudiante_id = :u and p.estado = 'enviada') as postulado
                from vacantes.invitaciones i
                join vacantes.vacantes v on v.id = i.vacante_id
                join vacantes.empresas e on e.id = i.empresa_id
                where i.estudiante_id = :u
                order by i.creada_en desc"""),
        {"u": cuenta.id},
    ).mappings().all()
    return [dict(f) for f in filas]


def marcar_vista(sesion: Session, cuenta: Cuenta, invitacion_id: UUID) -> dict:
    fila = sesion.execute(
        text("""update vacantes.invitaciones set vista_en = coalesce(vista_en, now())
                where id = :i and estudiante_id = :u returning id, vista_en"""),
        {"i": invitacion_id, "u": cuenta.id},
    ).mappings().first()
    if fila is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No existe esa invitación")
    sesion.commit()
    return dict(fila)


# ----- Empresa -----

def puede_contactar(sesion: Session, estudiante_id: UUID) -> bool:
    vis = sesion.execute(
        text("select secciones_visibles from perfil.perfiles where estudiante_id = :u"), {"u": estudiante_id}
    ).scalar()
    return Visibilidad(**(vis or {})).contacto


def invitar(sesion: Session, cuenta: Cuenta, estudiante_id: UUID, vacante_id: UUID, mensaje: str | None) -> dict:
    empresa_id = empresa_de(sesion, cuenta)
    vacante = sesion.execute(
        text("select estado::text as estado from vacantes.vacantes where id = :v and empresa_id = :e"),
        {"v": vacante_id, "e": empresa_id},
    ).mappings().first()
    if vacante is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No existe esa vacante en tu empresa")
    if vacante["estado"] != "vigente":
        raise HTTPException(status.HTTP_409_CONFLICT, "Solo se puede invitar a vacantes vigentes")
    es_candidato = sesion.execute(
        text("""select 1 from matching.coincidencias c join perfil.perfiles p on p.id = c.perfil_id
                join identidad.usuarios u on u.id = p.estudiante_id
                where p.estudiante_id = :u and c.vacante_id = :v and u.estado = 'activo'"""),
        {"u": estudiante_id, "v": vacante_id},
    ).first()
    if es_candidato is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Ese estudiante no es candidato de tu vacante")
    if not puede_contactar(sesion, estudiante_id):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Este estudiante no acepta invitaciones de empresas")
    fila = sesion.execute(
        text("""insert into vacantes.invitaciones (vacante_id, estudiante_id, empresa_id, enviada_por, mensaje)
                values (:v, :u, :e, :a, :m)
                on conflict (vacante_id, estudiante_id) do nothing
                returning id, creada_en"""),
        {"v": vacante_id, "u": estudiante_id, "e": empresa_id, "a": cuenta.id, "m": (mensaje or "").strip() or None},
    ).mappings().first()
    if fila is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Ya invitaste a este estudiante a esta vacante")
    registrar_evento(sesion, actor_id=cuenta.id, actor_rol=cuenta.rol, accion="invitar_candidato",
                     entidad="vacante", entidad_id=vacante_id, detalle={"estudiante_id": str(estudiante_id)})
    sesion.commit()
    return {"id": fila["id"], "creada_en": fila["creada_en"], "vacante_id": vacante_id, "estudiante_id": estudiante_id}
