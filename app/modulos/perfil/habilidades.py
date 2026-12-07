"""Habilidades e idiomas del perfil (tabla perfil.perfil_habilidades)."""
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.auditoria import registrar_evento
from app.core.cuenta import Cuenta
from app.modulos.perfil.esquemas import NIVELES_HABILIDAD, NIVELES_MCER, HabilidadPerfil
from app.modulos.perfil.servicio import obtener_perfil_id


def etiqueta_nivel(categoria: str, nivel: int | None) -> str | None:
    if nivel is None:
        return None
    return (NIVELES_MCER if categoria == "idioma" else NIVELES_HABILIDAD).get(nivel)


def asignar(sesion: Session, cuenta: Cuenta, habilidad_id: UUID, datos: HabilidadPerfil) -> dict:
    pid = obtener_perfil_id(sesion, cuenta)
    hab = sesion.execute(
        text("select nombre, categoria::text as categoria from catalogo.habilidades where id = :h"), {"h": habilidad_id}
    ).mappings().first()
    if hab is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Esa habilidad no está en el catálogo")
    if hab["categoria"] == "idioma" and datos.nivel is None:
        raise HTTPException(422, "Para un idioma indica el nivel: 1=A1, 2=A2, 3=B1, 4=B2, 5=C1, 6=C2")
    if hab["categoria"] != "idioma" and datos.nivel == 6:
        raise HTTPException(422, "Para habilidades que no son idioma el nivel va de 1 (básico) a 5 (experto)")

    # Si ya existía (por ejemplo, extraída del CV), la captura manual la reemplaza
    sesion.execute(
        text(
            """insert into perfil.perfil_habilidades (perfil_id, habilidad_id, nivel, origen, evidencia)
               values (:p, :h, :n, 'manual', :e)
               on conflict (perfil_id, habilidad_id)
               do update set nivel = excluded.nivel, evidencia = excluded.evidencia, origen = 'manual'"""
        ),
        {"p": pid, "h": habilidad_id, "n": datos.nivel, "e": datos.evidencia},
    )
    sesion.execute(text("update perfil.perfiles set actualizado_en = now() where id = :p"), {"p": pid})
    registrar_evento(sesion, actor_id=cuenta.id, actor_rol=cuenta.rol, accion="asignar_habilidad", entidad="habilidad",
                     entidad_id=habilidad_id, detalle={"nivel": datos.nivel})
    sesion.commit()
    return {
        "id": str(habilidad_id),
        "nombre": hab["nombre"],
        "categoria": hab["categoria"],
        "nivel": datos.nivel,
        "nivel_texto": etiqueta_nivel(hab["categoria"], datos.nivel),
        "evidencia": datos.evidencia,
        "origen": "manual",
    }


def quitar(sesion: Session, cuenta: Cuenta, habilidad_id: UUID) -> None:
    pid = obtener_perfil_id(sesion, cuenta)
    fila = sesion.execute(
        text("delete from perfil.perfil_habilidades where perfil_id = :p and habilidad_id = :h returning habilidad_id"),
        {"p": pid, "h": habilidad_id},
    ).first()
    if fila is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Esa habilidad no está en tu perfil")
    sesion.execute(text("update perfil.perfiles set actualizado_en = now() where id = :p"), {"p": pid})
    registrar_evento(sesion, actor_id=cuenta.id, actor_rol=cuenta.rol, accion="quitar_habilidad", entidad="habilidad",
                     entidad_id=habilidad_id)
    sesion.commit()
