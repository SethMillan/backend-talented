"""Listado y detalle de empresas con su calificación (promedio de las reseñas publicadas)."""
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.texto import normalizar
from app.modulos.empresas.logo import url as logo_url
from app.modulos.empresas.opciones import etiquetas
from app.modulos.vacantes.consulta import SIN_ACENTOS, VISIBLE

CATEGORIAS = ("clima_laboral", "estabilidad", "crecimiento", "trato_proceso")

# Promedios por empresa (solo reseñas publicadas) y número de vacantes vigentes
RESUMEN = f"""
  select e.id, e.nombre, e.sitio_web, e.ubicacion, e.descripcion, e.sector::text as sector, e.tamano::text as tamano, e.verificada, e.logo_actualizado_en,
         count(distinct r.id) as num_resenas,
         round(avg((r.clima_laboral + r.estabilidad + r.crecimiento + r.trato_proceso) / 4.0), 2) as calificacion,
         round(avg(r.clima_laboral), 2) as clima_laboral, round(avg(r.estabilidad), 2) as estabilidad,
         round(avg(r.crecimiento), 2) as crecimiento, round(avg(r.trato_proceso), 2) as trato_proceso,
         (select count(*) from vacantes.vacantes v where v.empresa_id = e.id and {VISIBLE}) as vacantes_vigentes
  from vacantes.empresas e
  left join reputacion.resenas r on r.empresa_id = e.id and r.estado = 'publicada'
  where e.estado = 'activa' {{filtro}}
  group by e.id
"""


def _numeros(fila: dict) -> dict:
    d = dict(fila)
    for k in ("calificacion", *CATEGORIAS):
        d[k] = float(d[k]) if d[k] is not None else None
    d["promedios"] = {k: d.pop(k) for k in CATEGORIAS}
    d["logo_url"] = logo_url(d["id"], d.pop("logo_actualizado_en"))
    return etiquetas(d)


def listar(sesion: Session, *, q: str | None, ubicacion: str | None, con_vacantes: bool, ordenar: str,
           pagina: int, por_pagina: int, sector: str | None = None, tamano: str | None = None) -> dict:
    filtros, params = [], {}
    if sector:
        filtros.append("e.sector = cast(:sector as vacantes.sector_empresa)")
        params["sector"] = sector
    if tamano:
        filtros.append("e.tamano = cast(:tamano as vacantes.tamano_empresa)")
        params["tamano"] = tamano
    if q:
        filtros.append("e.nombre_normalizado like :q")
        params["q"] = f"%{normalizar(q)}%"
    if ubicacion:
        filtros.append(f"{SIN_ACENTOS.format(col='e.ubicacion')} like :ub")
        params["ub"] = f"%{normalizar(ubicacion)}%"
    consulta = RESUMEN.replace("{filtro}", "".join(f" and {f}" for f in filtros))
    externo = "where vacantes_vigentes > 0" if con_vacantes else ""
    orden = {
        "calificacion": "calificacion desc nulls last, num_resenas desc, nombre",
        "vacantes": "vacantes_vigentes desc, nombre",
        "nombre": "nombre",
    }[ordenar]
    total = sesion.execute(text(f"select count(*) from ({consulta}) x {externo}"), params).scalar_one()
    filas = sesion.execute(
        text(f"select * from ({consulta}) x {externo} order by {orden} limit :lim offset :off"),
        {**params, "lim": por_pagina, "off": (pagina - 1) * por_pagina},
    ).mappings().all()
    return {"total": total, "pagina": pagina, "por_pagina": por_pagina,
            "empresas": [{k: v for k, v in _numeros(f).items() if k != "descripcion"} for f in filas]}


def detalle(sesion: Session, empresa_id: UUID) -> dict:
    fila = sesion.execute(text(RESUMEN.replace("{filtro}", " and e.id = :id")), {"id": empresa_id}).mappings().first()
    if fila is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "La empresa no existe o no está activa")
    vacantes = sesion.execute(
        text(f"""select v.id, v.titulo, v.ciudad, v.estado_mx, v.modalidad::text as modalidad, v.tipo::text as tipo, v.publicada_en
                 from vacantes.vacantes v join vacantes.empresas e on e.id = v.empresa_id
                 where v.empresa_id = :id and {VISIBLE} order by v.publicada_en desc limit 20"""),
        {"id": empresa_id},
    ).mappings().all()
    return {**_numeros(fila), "vacantes": [dict(v) for v in vacantes]}
