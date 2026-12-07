"""Lectura y edición del perfil del estudiante."""
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.auditoria import registrar_evento
from app.core.cuenta import Cuenta
from app.modulos.perfil.esquemas import CambiosPerfil, Visibilidad

CAMPOS_ESTUDIANTE = ("institucion", "carrera", "semestre", "es_egresado", "fecha_nacimiento")
CAMPOS_PERFIL = ("resumen", "datos_revisados")


def obtener_perfil_id(sesion: Session, cuenta: Cuenta) -> UUID:
    perfil_id = sesion.execute(
        text("select id from perfil.perfiles where estudiante_id = :u"), {"u": cuenta.id}
    ).scalar_one_or_none()
    if perfil_id is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Esta cuenta no tiene perfil de estudiante")
    return perfil_id


def leer_perfil(sesion: Session, usuario_id: UUID) -> dict:
    """Perfil completo del estudiante (sin filtrar por visibilidad)."""
    base = sesion.execute(
        text(
            """select p.id as perfil_id, u.nombre, u.correo, p.resumen, p.secciones_visibles, p.datos_revisados,
                      e.institucion, e.carrera, e.semestre, e.es_egresado, e.fecha_nacimiento, p.actualizado_en
               from perfil.perfiles p
               join perfil.estudiantes e on e.usuario_id = p.estudiante_id
               join identidad.usuarios u on u.id = e.usuario_id
               where p.estudiante_id = :u"""
        ),
        {"u": usuario_id},
    ).mappings().first()
    if base is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Esta cuenta no tiene perfil de estudiante")
    pid = base["perfil_id"]
    estudios = sesion.execute(
        text("""select id, institucion, titulo, nivel::text as nivel, fecha_inicio, fecha_fin, en_curso, origen::text as origen
                from perfil.estudios where perfil_id = :p order by fecha_inicio desc nulls last"""),
        {"p": pid},
    ).mappings().all()
    experiencias = sesion.execute(
        text("""select id, organizacion, puesto, tipo::text as tipo, descripcion, fecha_inicio, fecha_fin, origen::text as origen
                from perfil.experiencias where perfil_id = :p order by fecha_inicio desc nulls last"""),
        {"p": pid},
    ).mappings().all()
    habilidades = sesion.execute(
        text("""select h.id, h.nombre, h.categoria::text as categoria, ph.nivel, ph.evidencia, ph.origen::text as origen
                from perfil.perfil_habilidades ph join catalogo.habilidades h on h.id = ph.habilidad_id
                where ph.perfil_id = :p order by h.nombre"""),
        {"p": pid},
    ).mappings().all()
    from app.modulos.perfil.habilidades import etiqueta_nivel  # import local para evitar ciclo

    habilidades = [{**dict(x), "nivel_texto": etiqueta_nivel(x["categoria"], x["nivel"])} for x in habilidades]
    return {
        **{k: v for k, v in base.items() if k != "secciones_visibles"},
        "visibilidad": Visibilidad(**(base["secciones_visibles"] or {})).model_dump(),
        "estudios": [dict(x) for x in estudios],
        "experiencias": [dict(x) for x in experiencias],
        "habilidades": [dict(x) for x in habilidades if x["categoria"] != "idioma"],
        "idiomas": [dict(x) for x in habilidades if x["categoria"] == "idioma"],
        "insignias": _insignias(sesion, usuario_id),
    }


def _insignias(sesion: Session, usuario_id: UUID) -> list[dict]:
    from app.modulos.aprendizaje.insignias import de_usuario  # import local para evitar ciclo

    return de_usuario(sesion, usuario_id)


def actualizar_perfil(sesion: Session, cuenta: Cuenta, cambios: CambiosPerfil) -> dict:
    datos = cambios.model_dump(exclude_unset=True)
    if not datos:
        raise HTTPException(422, "No se envió ningún cambio")
    est = {k: v for k, v in datos.items() if k in CAMPOS_ESTUDIANTE}
    per = {k: v for k, v in datos.items() if k in CAMPOS_PERFIL}
    if est:
        sets = ", ".join(f"{k} = :{k}" for k in est)
        sesion.execute(text(f"update perfil.estudiantes set {sets} where usuario_id = :u"), {**est, "u": cuenta.id})
    if per:
        sets = ", ".join(f"{k} = :{k}" for k in per)
        sesion.execute(text(f"update perfil.perfiles set {sets} where estudiante_id = :u"), {**per, "u": cuenta.id})
    registrar_evento(sesion, actor_id=cuenta.id, actor_rol=cuenta.rol, accion="editar_perfil", entidad="perfil",
                     entidad_id=cuenta.id, detalle={"campos": sorted(datos)})
    sesion.commit()
    return leer_perfil(sesion, cuenta.id)


def cambiar_visibilidad(sesion: Session, cuenta: Cuenta, visibilidad: Visibilidad) -> dict:
    obtener_perfil_id(sesion, cuenta)
    sesion.execute(
        text("update perfil.perfiles set secciones_visibles = cast(:v as jsonb) where estudiante_id = :u"),
        {"v": visibilidad.model_dump_json(), "u": cuenta.id},
    )
    registrar_evento(sesion, actor_id=cuenta.id, actor_rol=cuenta.rol, accion="cambiar_visibilidad", entidad="perfil",
                     entidad_id=cuenta.id, detalle=visibilidad.model_dump())
    sesion.commit()
    return visibilidad.model_dump()
