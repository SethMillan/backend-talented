"""Consultas compartidas del módulo de vacantes."""
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import text
from sqlalchemy.orm import Session

COLUMNAS_VACANTE = """v.id, v.titulo, v.resumen, v.descripcion, v.enlace_aplicar, v.estado_mx, v.ciudad,
    v.modalidad::text as modalidad, v.tipo::text as tipo, v.carreras, v.estado::text as estado,
    v.publicada_en, v.vence_en, f.nombre as fuente, e.id as empresa_id, e.nombre as empresa"""

FROM_VACANTE = """vacantes.vacantes v
    join vacantes.fuentes f on f.id = v.fuente_id
    left join vacantes.empresas e on e.id = v.empresa_id"""


def id_fuente(sesion: Session, nombre: str) -> UUID:
    fid = sesion.execute(text("select id from vacantes.fuentes where nombre = :n"), {"n": nombre}).scalar_one_or_none()
    if fid is None:
        raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR, f"Falta la fuente '{nombre}'; aplica las migraciones")
    return fid


def habilidades_de(sesion: Session, vacante_id: UUID) -> list[dict]:
    filas = sesion.execute(
        text(
            """select h.id, h.nombre, h.categoria::text as categoria, vh.obligatoria, vh.nivel_minimo, vh.peso
               from vacantes.vacante_habilidades vh join catalogo.habilidades h on h.id = vh.habilidad_id
               where vh.vacante_id = :v order by vh.obligatoria desc, vh.peso desc, h.nombre"""
        ),
        {"v": vacante_id},
    ).mappings().all()
    return [dict(f) for f in filas]


def guardar_habilidades(sesion: Session, vacante_id: UUID, habilidades: list[dict]) -> None:
    """Reemplaza las habilidades requeridas de la vacante."""
    sesion.execute(text("delete from vacantes.vacante_habilidades where vacante_id = :v"), {"v": vacante_id})
    for h in habilidades:
        sesion.execute(
            text(
                """insert into vacantes.vacante_habilidades (vacante_id, habilidad_id, obligatoria, nivel_minimo, peso)
                   values (:v, :habilidad_id, :obligatoria, :nivel_minimo, :peso)
                   on conflict (vacante_id, habilidad_id) do nothing"""
            ),
            {"v": vacante_id, **h},
        )
