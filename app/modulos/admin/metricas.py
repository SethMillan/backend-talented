"""Métricas del panel de administración (una sola consulta por bloque, todo desde la base)."""
from sqlalchemy import text
from sqlalchemy.orm import Session


def _por(sesion: Session, consulta: str) -> dict:
    return {str(k): v for k, v in sesion.execute(text(consulta)).all()}


def obtener(sesion: Session) -> dict:
    uno = lambda q: sesion.execute(text(q)).scalar_one()  # noqa: E731
    coincidencia = uno("select round(avg(porcentaje), 2) from matching.coincidencias")
    return {
        "usuarios": {
            "por_rol": _por(sesion, "select rol::text, count(*) from identidad.usuarios group by 1"),
            "por_estado": _por(sesion, "select estado::text, count(*) from identidad.usuarios group by 1"),
            "por_proveedor": _por(sesion, "select coalesce(proveedor_auth::text, 'sin_dato'), count(*) from identidad.usuarios group by 1"),
            "nuevos_30_dias": uno("select count(*) from identidad.usuarios where creado_en > now() - interval '30 days'"),
            "activos_7_dias": uno("select count(*) from identidad.usuarios where ultimo_acceso_en > now() - interval '7 days'"),
            "registros_por_dia": [
                {"dia": d, "registros": n} for d, n in sesion.execute(text(
                    """select d::date, count(u.id) from generate_series(current_date - 29, current_date, interval '1 day') d
                       left join identidad.usuarios u on u.creado_en::date = d::date group by 1 order by 1"""
                )).all()
            ],
        },
        "empresas": _por(sesion, "select estado::text, count(*) from vacantes.empresas group by 1"),
        "vacantes": {
            "por_estado": _por(sesion, "select estado::text, count(*) from vacantes.vacantes group by 1"),
            "por_fuente": _por(sesion, """select f.nombre, count(v.id) from vacantes.fuentes f
                                          left join vacantes.vacantes v on v.fuente_id = f.id group by 1"""),
            "por_tipo": _por(sesion, "select tipo::text, count(*) from vacantes.vacantes where estado = 'vigente' group by 1"),
        },
        "perfiles": {
            "estudiantes": uno("select count(*) from perfil.perfiles"),
            "con_cv": uno("select count(distinct perfil_id) from perfil.cv_archivos"),
            "datos_revisados": uno("select count(*) from perfil.perfiles where datos_revisados"),
            "cv_procesados": _por(sesion, "select estado::text, count(*) from ia.tareas where tipo = 'analisis_cv' group by 1"),
            "cv_adaptados": _por(sesion, "select estado::text, count(*) from cv.cv_generados group by 1"),
        },
        "coincidencias": {
            "calculadas": uno("select count(*) from matching.coincidencias"),
            "promedio": float(coincidencia) if coincidencia is not None else None,
            "brechas_abiertas": uno("select count(*) from matching.gaps where estado = 'abierto'"),
            "brechas_disputadas": uno("select count(*) from matching.gaps where estado = 'disputado'"),
        },
        "aprendizaje": {
            "cursos_activos": uno("select count(*) from aprendizaje.cursos where estado = 'activo'"),
            "insignias_emitidas": uno("select count(*) from aprendizaje.insignias"),
            "insignias_30_dias": uno("select count(*) from aprendizaje.insignias where emitida_en > now() - interval '30 days'"),
        },
        "reputacion": {
            "resenas": _por(sesion, "select estado::text, count(*) from reputacion.resenas group by 1"),
            "reportes_pendientes": uno("select count(*) from reputacion.reportes_resena where estado in ('abierto', 'aclaracion_solicitada')"),
        },
    }
