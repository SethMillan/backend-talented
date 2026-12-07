"""Lo que hace Talented cuando el servicio de cursos registra un curso o emite una insignia."""
import json

from fastapi import HTTPException, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.auditoria import registrar_evento
from app.core.texto import normalizar
from app.modulos.aprendizaje.esquemas import CursoExterno, EmisionInsignia

COLUMNAS_CURSO = """c.id, c.id_externo, c.titulo, c.descripcion, c.habilidad_id, h.nombre as habilidad, c.nivel_acreditado,
    c.calificacion_minima, c.generado_por_ia, c.estado::text as estado, c.video_url, c.lecciones, c.creado_en, c.actualizado_en"""


def _resolver_habilidad(sesion: Session, datos: CursoExterno):
    if datos.habilidad_id:
        fila = sesion.execute(text("select id from catalogo.habilidades where id = :h"), {"h": datos.habilidad_id}).first()
    else:
        n = normalizar(datos.habilidad)
        fila = sesion.execute(
            text("""select id from catalogo.habilidades where nombre_normalizado = :n
                    union select habilidad_id from catalogo.habilidad_alias where alias_normalizado = :n limit 1"""),
            {"n": n},
        ).first()
    if fila is None:
        raise HTTPException(422, "La habilidad no está en el catálogo de Talented")
    return fila[0]


def registrar_curso(sesion: Session, id_externo: str, datos: CursoExterno) -> dict:
    habilidad_id = _resolver_habilidad(sesion, datos)
    fila = sesion.execute(
        text(
            """insert into aprendizaje.cursos (id_externo, titulo, descripcion, habilidad_id, nivel_acreditado,
                                                calificacion_minima, generado_por_ia, estado, video_url, lecciones)
               values (:ext, :titulo, :descripcion, :hab, :nivel, :minima, :ia, cast(:estado as aprendizaje.estado_curso),
                       :video, cast(:lecciones as jsonb))
               on conflict (id_externo) do update set titulo = excluded.titulo, descripcion = excluded.descripcion,
                 habilidad_id = excluded.habilidad_id, nivel_acreditado = excluded.nivel_acreditado,
                 calificacion_minima = excluded.calificacion_minima, generado_por_ia = excluded.generado_por_ia,
                 estado = excluded.estado, video_url = excluded.video_url, lecciones = excluded.lecciones
               returning id, (xmax = 0) as nuevo"""
        ),
        {"ext": id_externo, "titulo": datos.titulo, "descripcion": datos.descripcion, "hab": habilidad_id,
         "nivel": datos.nivel_acreditado, "minima": datos.calificacion_minima, "ia": datos.generado_por_ia, "estado": datos.estado,
         "video": datos.video_url, "lecciones": json.dumps([l.model_dump() for l in datos.lecciones])},
    ).mappings().one()
    registrar_evento(sesion, actor_rol=None, accion="registrar_curso" if fila["nuevo"] else "actualizar_curso",
                     entidad="curso", entidad_id=fila["id"], detalle={"id_externo": id_externo, "origen": "servicio_cursos"})
    sesion.commit()
    curso = sesion.execute(
        text(f"select {COLUMNAS_CURSO} from aprendizaje.cursos c join catalogo.habilidades h on h.id = c.habilidad_id where c.id = :id"),
        {"id": fila["id"]},
    ).mappings().one()
    from app.modulos.aprendizaje.insignias import con_videos

    return {**con_videos(dict(curso)), "nuevo": fila["nuevo"]}


def emitir_insignia(sesion: Session, datos: EmisionInsignia) -> dict:
    curso = sesion.execute(
        text("""select c.id, c.titulo, c.habilidad_id, c.nivel_acreditado, c.calificacion_minima, c.estado::text as estado,
                       h.nombre as habilidad
                from aprendizaje.cursos c join catalogo.habilidades h on h.id = c.habilidad_id where c.id_externo = :e"""),
        {"e": datos.curso_id_externo},
    ).mappings().first()
    if curso is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Ese curso no está registrado; regístralo primero con PUT /integraciones/cursos/{id}")
    if curso["estado"] != "activo":
        raise HTTPException(status.HTTP_409_CONFLICT, "El curso está retirado")

    if datos.estudiante.auth_user_id:
        filtro, valor = "auth_user_id = :v", datos.estudiante.auth_user_id
    else:
        filtro, valor = "correo = :v", datos.estudiante.correo
    est = sesion.execute(
        text(f"select id, rol::text as rol, estado::text as estado from identidad.usuarios where {filtro}"), {"v": valor}
    ).mappings().first()
    if est is None or est["rol"] != "estudiante":
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No hay un estudiante registrado en Talented con ese identificador")
    if est["estado"] != "activo":
        raise HTTPException(status.HTTP_409_CONFLICT, "La cuenta del estudiante no está activa")

    if datos.resultado < float(curso["calificacion_minima"]):
        raise HTTPException(422, f"El resultado {datos.resultado} no alcanza la calificación mínima del curso ({curso['calificacion_minima']})")

    # Una insignia por curso; si vuelve a aprobarlo con mejor resultado, se actualiza
    fila = sesion.execute(
        text(
            """insert into aprendizaje.insignias (usuario_id, curso_id, habilidad_id, resultado, contenido_cubierto, emitida_en)
               values (:u, :c, :h, :r, :cont, coalesce(:fecha, now()))
               on conflict (usuario_id, curso_id) do update set
                 resultado = greatest(aprendizaje.insignias.resultado, excluded.resultado),
                 contenido_cubierto = coalesce(excluded.contenido_cubierto, aprendizaje.insignias.contenido_cubierto),
                 emitida_en = case when excluded.resultado > aprendizaje.insignias.resultado
                                   then excluded.emitida_en else aprendizaje.insignias.emitida_en end
               returning id, codigo_verificacion, resultado, emitida_en, (xmax = 0) as nueva"""
        ),
        {"u": est["id"], "c": curso["id"], "h": curso["habilidad_id"], "r": datos.resultado,
         "cont": datos.contenido_cubierto, "fecha": datos.aprobado_en},
    ).mappings().one()

    # La habilidad queda en el perfil con origen 'insignia'; nunca baja un nivel que ya tenía
    sesion.execute(
        text(
            """insert into perfil.perfil_habilidades (perfil_id, habilidad_id, nivel, origen, evidencia)
               select p.id, :h, :n, 'insignia', :ev from perfil.perfiles p where p.estudiante_id = :u
               on conflict (perfil_id, habilidad_id) do update set
                 nivel = case when excluded.nivel is null then perfil.perfil_habilidades.nivel
                              when perfil.perfil_habilidades.nivel is null then excluded.nivel
                              else greatest(perfil.perfil_habilidades.nivel, excluded.nivel) end,
                 -- solo pasa a 'insignia' si la insignia acredita al menos el nivel que ya tenía
                 origen = case when perfil.perfil_habilidades.nivel is null
                                 or coalesce(excluded.nivel, 0) >= perfil.perfil_habilidades.nivel
                               then 'insignia'::perfil.origen_habilidad else perfil.perfil_habilidades.origen end,
                 evidencia = case when perfil.perfil_habilidades.nivel is null
                                    or coalesce(excluded.nivel, 0) >= perfil.perfil_habilidades.nivel
                                  then excluded.evidencia else perfil.perfil_habilidades.evidencia end"""
        ),
        {"h": curso["habilidad_id"], "n": curso["nivel_acreditado"], "u": est["id"],
         "ev": f"Insignia: {curso['titulo']} ({float(fila['resultado']):g}/100)"},
    )
    sesion.execute(text("update perfil.perfiles set actualizado_en = now() where estudiante_id = :u"), {"u": est["id"]})
    registrar_evento(sesion, actor_id=est["id"], actor_rol="estudiante", accion="emitir_insignia", entidad="insignia",
                     entidad_id=fila["id"], detalle={"curso": datos.curso_id_externo, "resultado": datos.resultado, "origen": "servicio_cursos"})
    sesion.commit()
    return {
        "insignia_id": str(fila["id"]), "nueva": fila["nueva"], "codigo_verificacion": fila["codigo_verificacion"],
        "resultado": float(fila["resultado"]), "emitida_en": fila["emitida_en"],
        "habilidad": curso["habilidad"], "nivel_acreditado": curso["nivel_acreditado"],
    }
