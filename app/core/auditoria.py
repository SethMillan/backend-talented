"""Registro de eventos en auditoria.eventos_auditoria (solo inserción, RNF-22)."""
import json
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session


def registrar_evento(
    sesion: Session,
    *,
    accion: str,
    entidad: str,
    actor_id: UUID | None = None,
    actor_rol: str | None = None,
    entidad_id: UUID | None = None,
    motivo: str | None = None,
    detalle: dict | None = None,
) -> None:
    """Agrega el evento a la transacción en curso; se guarda cuando el llamador hace commit."""
    sesion.execute(
        text(
            """insert into auditoria.eventos_auditoria (actor_id, actor_rol, accion, entidad, entidad_id, motivo, detalle)
               values (:actor, :rol, :accion, :entidad, :eid, :motivo, cast(:detalle as jsonb))"""
        ),
        {
            "actor": actor_id,
            "rol": actor_rol,
            "accion": accion,
            "entidad": entidad,
            "eid": entidad_id,
            "motivo": motivo,
            "detalle": json.dumps(detalle or {}),
        },
    )
