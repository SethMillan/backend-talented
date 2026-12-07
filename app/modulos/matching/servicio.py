"""Calcula, guarda y consulta coincidencias y brechas (matching.coincidencias / matching.gaps)."""
import json
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.auditoria import registrar_evento
from app.core.cuenta import Cuenta
from app.modulos.matching import motor
from app.modulos.perfil.esquemas import NIVELES_HABILIDAD, NIVELES_MCER


def _datos_perfil(sesion: Session, usuario_id: UUID) -> dict:
    fila = sesion.execute(
        text(
            """select p.id, e.carrera, greatest(p.actualizado_en, e.actualizado_en) as actualizado_en
               from perfil.perfiles p join perfil.estudiantes e on e.usuario_id = p.estudiante_id
               where p.estudiante_id = :u"""
        ),
        {"u": usuario_id},
    ).mappings().first()
    if fila is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Esta cuenta no tiene perfil de estudiante")
    habilidades = {
        str(h): n for h, n in sesion.execute(
            text("select habilidad_id, nivel from perfil.perfil_habilidades where perfil_id = :p"), {"p": fila["id"]}
        ).all()
    }
    return {**dict(fila), "habilidades": habilidades}


def _requisitos(sesion: Session, vacante_ids: list[UUID]) -> dict[str, list[motor.Requisito]]:
    por_vacante: dict[str, list[motor.Requisito]] = {str(v): [] for v in vacante_ids}
    for f in sesion.execute(
        text(
            """select vh.vacante_id, h.id, h.nombre, h.categoria::text, vh.obligatoria, vh.nivel_minimo, vh.peso
               from vacantes.vacante_habilidades vh join catalogo.habilidades h on h.id = vh.habilidad_id
               where vh.vacante_id = any(:ids)"""
        ),
        {"ids": vacante_ids},
    ).all():
        por_vacante[str(f[0])].append(motor.Requisito(str(f[1]), f[2], f[3], f[4], f[5], f[6]))
    return por_vacante


def calcular_y_guardar(sesion: Session, usuario_id: UUID, vacante_ids: list[UUID], *, forzar: bool = False) -> dict[str, dict]:
    """Devuelve {vacante_id: {porcentaje, explicacion, coincidencia_id}}; recalcula solo lo desactualizado."""
    if not vacante_ids:
        return {}
    perfil = _datos_perfil(sesion, usuario_id)
    vacantes = {
        str(f["id"]): f for f in sesion.execute(
            text("select id, carreras, actualizado_en from vacantes.vacantes where id = any(:ids)"), {"ids": vacante_ids}
        ).mappings()
    }
    guardadas = {
        str(f["vacante_id"]): f for f in sesion.execute(
            text("""select id, vacante_id, porcentaje, explicacion, calculada_en, version_algoritmo
                    from matching.coincidencias where perfil_id = :p and vacante_id = any(:ids)"""),
            {"p": perfil["id"], "ids": vacante_ids},
        ).mappings()
    }
    pendientes = [
        v for v in vacantes
        if forzar or v not in guardadas or guardadas[v]["version_algoritmo"] != motor.VERSION
        or guardadas[v]["calculada_en"] < max(perfil["actualizado_en"], vacantes[v]["actualizado_en"])
    ]
    resultado = {v: {"porcentaje": float(g["porcentaje"]), "explicacion": g["explicacion"], "coincidencia_id": str(g["id"])}
                 for v, g in guardadas.items() if v not in pendientes}
    if pendientes:
        requisitos = _requisitos(sesion, pendientes)
        for v in pendientes:
            r = motor.calcular(perfil["habilidades"], perfil["carrera"], requisitos[v], vacantes[v]["carreras"] or [])
            cid = sesion.execute(
                text(
                    """insert into matching.coincidencias (perfil_id, vacante_id, porcentaje, explicacion, version_algoritmo)
                       values (:p, :v, :pct, :exp, :ver)
                       on conflict (perfil_id, vacante_id) do update set porcentaje = excluded.porcentaje,
                         explicacion = excluded.explicacion, version_algoritmo = excluded.version_algoritmo, calculada_en = now()
                       returning id"""
                ),
                {"p": perfil["id"], "v": v, "pct": r.porcentaje, "exp": r.explicacion, "ver": motor.VERSION},
            ).scalar_one()
            _guardar_brechas(sesion, cid, r.brechas)
            resultado[v] = {"porcentaje": r.porcentaje, "explicacion": r.explicacion, "coincidencia_id": str(cid)}
        sesion.commit()
    return resultado


def _guardar_brechas(sesion: Session, coincidencia_id: UUID, brechas: list[motor.Brecha]) -> None:
    """Reemplaza las brechas; las que el estudiante marcó como incorrectas conservan esa marca."""
    disputadas = set(sesion.execute(
        text("select habilidad_id::text from matching.gaps where coincidencia_id = :c and marcado_incorrecto"), {"c": coincidencia_id}
    ).scalars())
    sesion.execute(text("delete from matching.gaps where coincidencia_id = :c"), {"c": coincidencia_id})
    for b in brechas:
        en_disputa = b.habilidad_id in disputadas
        sesion.execute(
            text(
                """insert into matching.gaps (coincidencia_id, habilidad_id, estado, marcado_incorrecto, evidencia)
                   values (:c, :h, cast(:e as matching.estado_gap), :m, :ev)"""
            ),
            {"c": coincidencia_id, "h": b.habilidad_id, "e": "disputado" if en_disputa else "abierto", "m": en_disputa,
             "ev": json.dumps({"tipo": b.tipo, "nivel_actual": b.nivel_actual, "nivel_requerido": b.nivel_requerido,
                               "obligatoria": b.obligatoria})},
        )


def _texto_nivel(categoria: str, nivel: int | None) -> str | None:
    if nivel is None:
        return None
    return (NIVELES_MCER if categoria == "idioma" else NIVELES_HABILIDAD).get(nivel)


def detalle(sesion: Session, cuenta: Cuenta, vacante_id: UUID) -> dict:
    existe = sesion.execute(text("select 1 from vacantes.vacantes where id = :v"), {"v": vacante_id}).first()
    if existe is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "La vacante no existe")
    base = calcular_y_guardar(sesion, cuenta.id, [vacante_id])[str(vacante_id)]
    perfil = _datos_perfil(sesion, cuenta.id)
    requisitos = _requisitos(sesion, [vacante_id])[str(vacante_id)]
    brechas = sesion.execute(
        text(
            """select g.id, g.habilidad_id, h.nombre, h.categoria::text as categoria, g.estado::text as estado,
                      g.marcado_incorrecto, g.evidencia
               from matching.gaps g join catalogo.habilidades h on h.id = g.habilidad_id
               where g.coincidencia_id = :c order by h.nombre"""
        ),
        {"c": base["coincidencia_id"]},
    ).mappings().all()
    lista = []
    for b in brechas:
        datos = json.loads(b["evidencia"])
        actual, requerido = datos["nivel_actual"], datos["nivel_requerido"]
        lista.append({
            "id": str(b["id"]), "habilidad_id": str(b["habilidad_id"]), "habilidad": b["nombre"], "categoria": b["categoria"],
            "tipo": datos["tipo"], "obligatoria": datos["obligatoria"],
            "nivel_actual": actual, "nivel_actual_texto": _texto_nivel(b["categoria"], actual),
            "nivel_requerido": requerido, "nivel_requerido_texto": _texto_nivel(b["categoria"], requerido),
            "estado": b["estado"], "marcado_incorrecto": b["marcado_incorrecto"],
        })
    lista.sort(key=lambda b: not b["obligatoria"])  # primero lo obligatorio
    # Para cada brecha, los cursos que la cierran (así el estudiante sabe cómo calificar)
    from app.modulos.aprendizaje.insignias import sugeridos_por_habilidad

    sugeridos = sugeridos_por_habilidad(sesion, [b["habilidad_id"] for b in lista])
    for b in lista:
        b["cursos_sugeridos"] = sugeridos[b["habilidad_id"]]
    con_brecha = {b["habilidad_id"] for b in lista}
    return {
        "vacante_id": str(vacante_id),
        "porcentaje": base["porcentaje"],
        "explicacion": base["explicacion"],
        "version_algoritmo": motor.VERSION,
        "cumplidas": [q.nombre for q in requisitos if q.habilidad_id not in con_brecha],
        "brechas": lista,
        "carrera_coincide": motor.carrera_coincide(
            perfil["carrera"],
            sesion.execute(text("select carreras from vacantes.vacantes where id = :v"), {"v": vacante_id}).scalar_one() or [],
        ),
    }


def marcar_brecha(sesion: Session, cuenta: Cuenta, gap_id: UUID, incorrecta: bool) -> dict:
    """El estudiante indica que una brecha no aplica (p. ej. sí tiene la habilidad pero no la registró)."""
    fila = sesion.execute(
        text(
            """update matching.gaps g set marcado_incorrecto = :m,
                      estado = cast(case when :m then 'disputado' else 'abierto' end as matching.estado_gap)
               from matching.coincidencias c join perfil.perfiles p on p.id = c.perfil_id
               where g.id = :g and g.coincidencia_id = c.id and p.estudiante_id = :u
               returning g.id, g.estado::text as estado, g.marcado_incorrecto"""
        ),
        {"m": incorrecta, "g": gap_id, "u": cuenta.id},
    ).mappings().first()
    if fila is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No existe esa brecha en tus coincidencias")
    registrar_evento(sesion, actor_id=cuenta.id, actor_rol=cuenta.rol, accion="marcar_brecha", entidad="gap",
                     entidad_id=gap_id, detalle={"incorrecta": incorrecta})
    sesion.commit()
    return {"id": str(fila["id"]), "estado": fila["estado"], "marcado_incorrecto": fila["marcado_incorrecto"]}
