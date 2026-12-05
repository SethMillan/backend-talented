"""Catálogo de habilidades: búsqueda por nombre o alias (para autocompletar en el front)."""
from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.cuenta import Cuenta, obtener_cuenta
from app.core.db import obtener_sesion
from app.core.texto import normalizar

router = APIRouter(prefix="/habilidades", tags=["catálogo"])


@router.get("")
def buscar_habilidades(
    q: str | None = Query(default=None, max_length=80, description="Texto a buscar; acepta alias como 'js' o 'english'"),
    categoria: Literal["tecnica", "blanda", "herramienta", "idioma"] | None = None,
    limite: int = Query(default=20, ge=1, le=100),
    _: Cuenta = Depends(obtener_cuenta),
    sesion: Session = Depends(obtener_sesion),
):
    """Coincidencias exactas primero, luego por prefijo y al final por contenido."""
    termino = normalizar(q) if q else ""
    patron = termino.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    filas = sesion.execute(
        text(
            """select h.id, h.nombre, h.categoria::text as categoria,
                      min(case when h.nombre_normalizado = :t or a.alias_normalizado = :t then 0
                               when h.nombre_normalizado like :pre or a.alias_normalizado like :pre then 1
                               else 2 end) as rango
               from catalogo.habilidades h
               left join catalogo.habilidad_alias a on a.habilidad_id = h.id
               where (:t = '' or h.nombre_normalizado like :con or a.alias_normalizado like :con)
                 and (cast(:cat as text) is null or h.categoria::text = :cat)
               group by h.id
               order by rango, h.nombre
               limit :lim"""
        ),
        {"t": termino, "pre": f"{patron}%", "con": f"%{patron}%", "cat": categoria, "lim": limite},
    ).mappings().all()
    return [{k: v for k, v in f.items() if k != "rango"} for f in filas]
