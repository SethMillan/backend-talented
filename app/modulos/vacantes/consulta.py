"""Listado y detalle de vacantes para estudiantes (solo vigentes y de empresas activas)."""
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.texto import normalizar
from app.modulos.vacantes.comun import COLUMNAS_VACANTE, FROM_VACANTE, habilidades_de

VISIBLE = """v.estado = 'vigente' and (v.vence_en is null or v.vence_en > now())
    and (e.id is null or e.estado = 'activa')"""

MAX_ORDEN_COINCIDENCIA = 500

# Comparación sin acentos ni mayúsculas en SQL (misma idea que app/core/texto.normalizar)
SIN_ACENTOS = "lower(translate({col}, 'ÁÉÍÓÚÜÑáéíóúüñ', 'AEIOUUNaeiouun'))"


def listar(
    sesion: Session,
    *,
    q: str | None,
    estado_mx: str | None,
    ciudad: str | None,
    modalidad: str | None,
    tipo: str | None,
    carrera: str | None,
    habilidad_id: UUID | None,
    empresa_id: UUID | None,
    pagina: int,
    por_pagina: int,
    estudiante_id: UUID | None = None,
    ordenar: str = "recientes",
    minimo_coincidencia: float | None = None,
) -> dict:
    """Si `estudiante_id` viene, cada vacante trae su `coincidencia` (%) con ese perfil."""
    condiciones = [VISIBLE]
    params: dict = {}
    if q:
        condiciones.append("v.busqueda @@ websearch_to_tsquery('spanish', :q)")
        params["q"] = q
    if estado_mx:
        condiciones.append(f"{SIN_ACENTOS.format(col='v.estado_mx')} = :estado_mx")
        params["estado_mx"] = normalizar(estado_mx)
    if ciudad:
        condiciones.append(f"{SIN_ACENTOS.format(col='v.ciudad')} = :ciudad")
        params["ciudad"] = normalizar(ciudad)
    if modalidad:
        condiciones.append("v.modalidad = cast(:modalidad as vacantes.modalidad)")
        params["modalidad"] = modalidad
    if tipo:
        condiciones.append("v.tipo = cast(:tipo as vacantes.tipo_vacante)")
        params["tipo"] = tipo
    if carrera:
        condiciones.append(
            f"(cardinality(v.carreras) = 0 or exists (select 1 from unnest(v.carreras) c where {SIN_ACENTOS.format(col='c')} like :carrera))"
        )
        params["carrera"] = f"%{normalizar(carrera)}%"
    if habilidad_id:
        condiciones.append("exists (select 1 from vacantes.vacante_habilidades vh where vh.vacante_id = v.id and vh.habilidad_id = :hab)")
        params["hab"] = habilidad_id
    if empresa_id:
        condiciones.append("v.empresa_id = :emp")
        params["emp"] = empresa_id

    where = " and ".join(condiciones)
    total = sesion.execute(text(f"select count(*) from {FROM_VACANTE} where {where}"), params).scalar_one()
    orden = "ts_rank(v.busqueda, websearch_to_tsquery('spanish', :q)) desc, " if q else ""
    # Con un mínimo de coincidencia también se calcula todo, para que el total y las páginas sean correctos
    por_coincidencia = estudiante_id is not None and (ordenar == "coincidencia" or bool(minimo_coincidencia))
    filas = sesion.execute(
        text(
            f"""select {COLUMNAS_VACANTE} from {FROM_VACANTE} where {where}
                order by {orden}v.publicada_en desc limit :lim offset :off"""
        ),
        # Para ordenar por coincidencia se calculan hasta MAX_ORDEN_COINCIDENCIA vacantes y se pagina en memoria
        {**params, "lim": MAX_ORDEN_COINCIDENCIA if por_coincidencia else por_pagina,
         "off": 0 if por_coincidencia else (pagina - 1) * por_pagina},
    ).mappings().all()
    vacantes = [{k: v for k, v in f.items() if k != "descripcion"} | {"es_linkedin": "linkedin.com" in (f["enlace_aplicar"] or "")} for f in filas]

    if estudiante_id is not None and vacantes:
        from app.modulos.matching.servicio import calcular_y_guardar  # import local: matching depende de vacantes

        porcentajes = calcular_y_guardar(sesion, estudiante_id, [v["id"] for v in vacantes])
        for v in vacantes:
            v["coincidencia"] = porcentajes[str(v["id"])]["porcentaje"]
        if minimo_coincidencia:
            vacantes = [v for v in vacantes if v["coincidencia"] >= minimo_coincidencia]
            total = len(vacantes)
        if por_coincidencia:
            vacantes.sort(key=lambda v: v["coincidencia"], reverse=True)
            vacantes = vacantes[(pagina - 1) * por_pagina: pagina * por_pagina]
    return {"total": total, "pagina": pagina, "por_pagina": por_pagina, "vacantes": vacantes}


def detalle(sesion: Session, vacante_id: UUID) -> dict:
    fila = sesion.execute(
        text(
            f"""select {COLUMNAS_VACANTE}, e.sitio_web as empresa_sitio_web, e.ubicacion as empresa_ubicacion,
                       e.verificada as empresa_verificada, e.logo_actualizado_en as empresa_logo, f.tipo::text as tipo_fuente
                from {FROM_VACANTE} where v.id = :id and {VISIBLE}"""
        ),
        {"id": vacante_id},
    ).mappings().first()
    if fila is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "La vacante no existe o ya no está disponible")
    datos = dict(fila)
    from app.modulos.empresas.logo import url as logo_url  # import local: empresas depende de vacantes

    datos["empresa_logo_url"] = logo_url(datos["empresa_id"], datos.pop("empresa_logo")) if datos["empresa_id"] else None
    return {
        **datos,
        "es_linkedin": "linkedin.com" in (datos["enlace_aplicar"] or ""),
        "habilidades": habilidades_de(sesion, vacante_id),
    }
