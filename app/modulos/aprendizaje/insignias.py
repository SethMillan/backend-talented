"""Insignias del estudiante, verificación pública y catálogo de cursos."""
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.auditoria import registrar_evento
from app.core.cuenta import Cuenta
from app.modulos.aprendizaje import videos
from app.modulos.aprendizaje.integracion import COLUMNAS_CURSO

COLUMNAS_INSIGNIA = """i.id, i.habilidad_id, h.nombre as habilidad, h.categoria::text as categoria, c.titulo as curso,
    c.id_externo as curso_id_externo, c.nivel_acreditado, i.resultado, i.contenido_cubierto, i.codigo_verificacion,
    i.publica, i.emitida_en"""
FROM_INSIGNIA = """aprendizaje.insignias i
    join catalogo.habilidades h on h.id = i.habilidad_id
    left join aprendizaje.cursos c on c.id = i.curso_id"""


def de_usuario(sesion: Session, usuario_id: UUID) -> list[dict]:
    filas = sesion.execute(
        text(f"select {COLUMNAS_INSIGNIA} from {FROM_INSIGNIA} where i.usuario_id = :u order by i.emitida_en desc"),
        {"u": usuario_id},
    ).mappings().all()
    return [{**dict(f), "resultado": float(f["resultado"])} for f in filas]


def cambiar_publica(sesion: Session, cuenta: Cuenta, insignia_id: UUID, publica: bool) -> dict:
    fila = sesion.execute(
        text("update aprendizaje.insignias set publica = :p where id = :id and usuario_id = :u returning id"),
        {"p": publica, "id": insignia_id, "u": cuenta.id},
    ).first()
    if fila is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No existe esa insignia en tu cuenta")
    registrar_evento(sesion, actor_id=cuenta.id, actor_rol=cuenta.rol, accion="cambiar_visibilidad_insignia",
                     entidad="insignia", entidad_id=insignia_id, detalle={"publica": publica})
    sesion.commit()
    return next(i for i in de_usuario(sesion, cuenta.id) if i["id"] == insignia_id)


def verificar(sesion: Session, codigo: str) -> dict:
    """Datos mínimos para que un tercero confirme una insignia; solo si el estudiante la hizo pública."""
    fila = sesion.execute(
        text(
            f"""select u.nombre as estudiante, h.nombre as habilidad, c.titulo as curso, i.resultado, i.emitida_en,
                       i.contenido_cubierto
                from {FROM_INSIGNIA} join identidad.usuarios u on u.id = i.usuario_id
                where i.codigo_verificacion = :c and i.publica and u.estado = 'activo'"""
        ),
        {"c": codigo},
    ).mappings().first()
    if fila is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No hay una insignia pública con ese código")
    return {**dict(fila), "resultado": float(fila["resultado"]), "valida": True, "emitida_por": "Talented"}


def con_videos(curso: dict) -> dict:
    """Agrega las URL para incrustar del video principal y de cada lección."""
    lecciones = [{**l, "embed_url": videos.embed_url(l.get("video_url"))} for l in (curso.get("lecciones") or [])]
    return {
        **curso,
        "calificacion_minima": float(curso["calificacion_minima"]),
        "video_embed_url": videos.embed_url(curso.get("video_url")),
        "lecciones": lecciones,
        "duracion_total_min": sum(l.get("duracion_min") or 0 for l in lecciones) or None,
    }


def curso(sesion: Session, id_externo: str) -> dict:
    fila = sesion.execute(
        text(f"""select {COLUMNAS_CURSO} from aprendizaje.cursos c join catalogo.habilidades h on h.id = c.habilidad_id
                 where c.id_externo = :e and c.estado = 'activo'"""),
        {"e": id_externo},
    ).mappings().first()
    if fila is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "El curso no existe o ya no está disponible")
    return con_videos(dict(fila))


def cursos(sesion: Session, habilidad_id: UUID | None = None, solo_activos: bool = True) -> list[dict]:
    condiciones, params = [], {}
    if solo_activos:
        condiciones.append("c.estado = 'activo'")
    if habilidad_id:
        condiciones.append("c.habilidad_id = :h")
        params["h"] = habilidad_id
    where = f"where {' and '.join(condiciones)}" if condiciones else ""
    filas = sesion.execute(
        text(f"""select {COLUMNAS_CURSO} from aprendizaje.cursos c join catalogo.habilidades h on h.id = c.habilidad_id
                 {where} order by h.nombre, c.nivel_acreditado nulls first, c.titulo"""),
        params,
    ).mappings().all()
    # En el listado no van las lecciones completas, solo cuántas son y si hay video
    resultado = []
    for f in filas:
        c = con_videos(dict(f))
        c["num_lecciones"] = len(c.pop("lecciones"))
        c["tiene_video"] = bool(c["video_embed_url"]) or c["num_lecciones"] > 0
        resultado.append(c)
    return resultado


def sugeridos_por_habilidad(sesion: Session, habilidad_ids: list[str]) -> dict[str, list[dict]]:
    """Cursos activos que cierran cada habilidad (para las brechas de una coincidencia)."""
    resultado: dict[str, list[dict]] = {h: [] for h in habilidad_ids}
    if not habilidad_ids:
        return resultado
    for f in sesion.execute(
        text("""select habilidad_id::text as h, id_externo, titulo, nivel_acreditado from aprendizaje.cursos
                where estado = 'activo' and habilidad_id = any(cast(:ids as uuid[])) order by nivel_acreditado nulls first"""),
        {"ids": habilidad_ids},
    ).mappings():
        resultado[f["h"]].append({"curso_id_externo": f["id_externo"], "titulo": f["titulo"], "nivel_acreditado": f["nivel_acreditado"]})
    return resultado
