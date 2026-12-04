"""Alta, edición y borrado de estudios y experiencias del perfil.

Las dos tablas tienen la misma forma (filas por perfil con `origen`), así que comparten la lógica.
Lo que se captura aquí queda con origen 'manual'; lo extraído del CV usará 'extraido_cv'.
"""
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.auditoria import registrar_evento
from app.core.cuenta import Cuenta
from app.modulos.perfil.servicio import obtener_perfil_id

TABLAS = {
    "estudio": ("perfil.estudios", "nivel", "perfil.nivel_estudio"),
    "experiencia": ("perfil.experiencias", "tipo", "perfil.tipo_experiencia"),
}


def _columnas(datos: dict, col_enum: str, tipo_enum: str) -> tuple[list[str], list[str]]:
    cols = list(datos)
    vals = [f"cast(:{c} as {tipo_enum})" if c == col_enum else f":{c}" for c in cols]
    return cols, vals


def agregar(sesion: Session, cuenta: Cuenta, clase: str, datos: dict) -> dict:
    tabla, col_enum, tipo_enum = TABLAS[clase]
    pid = obtener_perfil_id(sesion, cuenta)
    cols, vals = _columnas(datos, col_enum, tipo_enum)
    nuevo_id = sesion.execute(
        text(f"insert into {tabla} (perfil_id, {', '.join(cols)}) values (:pid, {', '.join(vals)}) returning id"),
        {**datos, "pid": pid},
    ).scalar_one()
    _tocar_perfil(sesion, pid)
    registrar_evento(sesion, actor_id=cuenta.id, actor_rol=cuenta.rol, accion=f"agregar_{clase}", entidad=clase, entidad_id=nuevo_id)
    sesion.commit()
    return {"id": str(nuevo_id), **datos}


def editar(sesion: Session, cuenta: Cuenta, clase: str, item_id: UUID, datos: dict) -> dict:
    tabla, col_enum, tipo_enum = TABLAS[clase]
    pid = obtener_perfil_id(sesion, cuenta)
    cols, vals = _columnas(datos, col_enum, tipo_enum)
    sets = ", ".join(f"{c} = {v}" for c, v in zip(cols, vals))
    fila = sesion.execute(
        text(f"update {tabla} set {sets}, origen = 'manual' where id = :id and perfil_id = :pid returning id"),
        {**datos, "id": item_id, "pid": pid},
    ).first()
    if fila is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"No existe ese {clase} en tu perfil")
    _tocar_perfil(sesion, pid)
    registrar_evento(sesion, actor_id=cuenta.id, actor_rol=cuenta.rol, accion=f"editar_{clase}", entidad=clase, entidad_id=item_id)
    sesion.commit()
    return {"id": str(item_id), **datos}


def borrar(sesion: Session, cuenta: Cuenta, clase: str, item_id: UUID) -> None:
    tabla, _, _ = TABLAS[clase]
    pid = obtener_perfil_id(sesion, cuenta)
    fila = sesion.execute(
        text(f"delete from {tabla} where id = :id and perfil_id = :pid returning id"), {"id": item_id, "pid": pid}
    ).first()
    if fila is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"No existe ese {clase} en tu perfil")
    _tocar_perfil(sesion, pid)
    registrar_evento(sesion, actor_id=cuenta.id, actor_rol=cuenta.rol, accion=f"borrar_{clase}", entidad=clase, entidad_id=item_id)
    sesion.commit()


def _tocar_perfil(sesion: Session, pid: UUID) -> None:
    """Marca el perfil como cambiado (sirve para recalcular coincidencias más adelante)."""
    sesion.execute(text("update perfil.perfiles set actualizado_en = now() where id = :p"), {"p": pid})
