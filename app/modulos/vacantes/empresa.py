"""Vacantes publicadas por las empresas registradas en Talented (fuente 'Talented', tipo directa)."""
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.auditoria import registrar_evento
from app.core.cuenta import Cuenta
from app.modulos.vacantes.comun import COLUMNAS_VACANTE, FROM_VACANTE, guardar_habilidades, habilidades_de, id_fuente
from app.modulos.vacantes.esquemas import CambioEstado, VacanteEmpresa

CAMPOS = ("titulo", "resumen", "descripcion", "enlace_aplicar", "estado_mx", "ciudad", "carreras", "vence_en")


def empresa_de(sesion: Session, cuenta: Cuenta) -> UUID:
    fila = sesion.execute(
        text(
            """select e.id, e.estado::text as estado from vacantes.empresa_miembros m
               join vacantes.empresas e on e.id = m.empresa_id where m.usuario_id = :u limit 1"""
        ),
        {"u": cuenta.id},
    ).mappings().first()
    if fila is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Tu cuenta no pertenece a ninguna empresa")
    if fila["estado"] != "activa":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "La empresa está suspendida; no puede publicar ni editar vacantes")
    return fila["id"]


def _validar_habilidades(sesion: Session, datos: VacanteEmpresa) -> None:
    ids = [h.habilidad_id for h in datos.habilidades]
    if not ids:
        return
    existentes = set(sesion.execute(text("select id from catalogo.habilidades where id = any(:ids)"), {"ids": ids}).scalars())
    faltan = [str(i) for i in ids if i not in existentes]
    if faltan:
        raise HTTPException(422, f"Habilidades que no están en el catálogo: {', '.join(faltan)}")


def _vacante_propia(sesion: Session, empresa_id: UUID, vacante_id: UUID) -> dict:
    fila = sesion.execute(
        text(f"select {COLUMNAS_VACANTE} from {FROM_VACANTE} where v.id = :id and v.empresa_id = :e"),
        {"id": vacante_id, "e": empresa_id},
    ).mappings().first()
    if fila is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No existe esa vacante en tu empresa")
    return {**dict(fila), "habilidades": habilidades_de(sesion, vacante_id)}


def publicar(sesion: Session, cuenta: Cuenta, datos: VacanteEmpresa) -> dict:
    empresa_id = empresa_de(sesion, cuenta)
    _validar_habilidades(sesion, datos)
    valores = datos.model_dump(include=set(CAMPOS))
    vid = sesion.execute(
        text(
            """insert into vacantes.vacantes (fuente_id, empresa_id, publicada_por, titulo, resumen, descripcion, enlace_aplicar,
                                              estado_mx, ciudad, modalidad, tipo, carreras, vence_en)
               values (:f, :e, :u, :titulo, :resumen, :descripcion, :enlace_aplicar, :estado_mx, :ciudad,
                       cast(:modalidad as vacantes.modalidad), cast(:tipo as vacantes.tipo_vacante), :carreras,
                       coalesce(:vence_en, now() + interval '60 days'))
               returning id"""
        ),
        {**valores, "modalidad": datos.modalidad, "tipo": datos.tipo, "f": id_fuente(sesion, "Talented"), "e": empresa_id, "u": cuenta.id},
    ).scalar_one()
    guardar_habilidades(sesion, vid, [h.model_dump() for h in datos.habilidades])
    registrar_evento(sesion, actor_id=cuenta.id, actor_rol=cuenta.rol, accion="publicar_vacante", entidad="vacante", entidad_id=vid)
    sesion.commit()
    return _vacante_propia(sesion, empresa_id, vid)


def editar(sesion: Session, cuenta: Cuenta, vacante_id: UUID, datos: VacanteEmpresa) -> dict:
    empresa_id = empresa_de(sesion, cuenta)
    _vacante_propia(sesion, empresa_id, vacante_id)
    _validar_habilidades(sesion, datos)
    valores = datos.model_dump(include=set(CAMPOS))
    sesion.execute(
        text(
            """update vacantes.vacantes set titulo = :titulo, resumen = :resumen, descripcion = :descripcion,
                   enlace_aplicar = :enlace_aplicar, estado_mx = :estado_mx, ciudad = :ciudad,
                   modalidad = cast(:modalidad as vacantes.modalidad), tipo = cast(:tipo as vacantes.tipo_vacante),
                   carreras = :carreras, vence_en = coalesce(:vence_en, vence_en)
               where id = :id"""
        ),
        {**valores, "modalidad": datos.modalidad, "tipo": datos.tipo, "id": vacante_id},
    )
    guardar_habilidades(sesion, vacante_id, [h.model_dump() for h in datos.habilidades])
    registrar_evento(sesion, actor_id=cuenta.id, actor_rol=cuenta.rol, accion="editar_vacante", entidad="vacante", entidad_id=vacante_id)
    sesion.commit()
    return _vacante_propia(sesion, empresa_id, vacante_id)


def cambiar_estado(sesion: Session, cuenta: Cuenta, vacante_id: UUID, cambio: CambioEstado) -> dict:
    empresa_id = empresa_de(sesion, cuenta)
    actual = _vacante_propia(sesion, empresa_id, vacante_id)
    if actual["estado"] == "retirada":
        raise HTTPException(status.HTTP_409_CONFLICT, "La vacante está retirada; publica una nueva")
    sesion.execute(
        text("update vacantes.vacantes set estado = cast(:e as vacantes.estado_vacante) where id = :id"),
        {"e": cambio.estado, "id": vacante_id},
    )
    registrar_evento(sesion, actor_id=cuenta.id, actor_rol=cuenta.rol, accion=f"vacante_{cambio.estado}", entidad="vacante",
                     entidad_id=vacante_id, detalle={"antes": actual["estado"]})
    sesion.commit()
    return _vacante_propia(sesion, empresa_id, vacante_id)


def ver_propia(sesion: Session, cuenta: Cuenta, vacante_id: UUID) -> dict:
    return _vacante_propia(sesion, empresa_de(sesion, cuenta), vacante_id)


def listar_propias(sesion: Session, cuenta: Cuenta) -> list[dict]:
    empresa_id = empresa_de(sesion, cuenta)
    filas = sesion.execute(
        text(f"select {COLUMNAS_VACANTE} from {FROM_VACANTE} where v.empresa_id = :e order by v.publicada_en desc"),
        {"e": empresa_id},
    ).mappings().all()
    return [dict(f) for f in filas]
