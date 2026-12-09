"""Reglas de negocio del módulo de identidad."""
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.auditoria import registrar_evento
from app.core.config import obtener_configuracion
from app.core.seguridad import Identidad
from app.core.texto import normalizar
from app.modulos.identidad.esquemas import SolicitudRegistro


def registrar_cuenta(sesion: Session, identidad: Identidad, datos: SolicitudRegistro) -> dict:
    """Crea la cuenta, el consentimiento y el perfil (estudiante) o la empresa, todo en una transacción."""
    if not identidad.correo:
        raise HTTPException(422, "El token no trae correo; no se puede registrar")

    existe = sesion.execute(
        text("select 1 from identidad.usuarios where auth_user_id = :id or correo = :correo"),
        {"id": identidad.auth_user_id, "correo": identidad.correo},
    ).first()
    if existe:
        raise HTTPException(status.HTTP_409_CONFLICT, "Esta cuenta ya está registrada")

    rol = "estudiante" if datos.tipo == "estudiante" else "reclutador"
    usuario_id: UUID = sesion.execute(
        text(
            """insert into identidad.usuarios (auth_user_id, correo, nombre, rol, proveedor_auth, ultimo_acceso_en)
               values (:auth, :correo, :nombre, :rol, :proveedor, now()) returning id"""
        ),
        {
            "auth": identidad.auth_user_id,
            "correo": identidad.correo,
            "nombre": datos.nombre or identidad.nombre,
            "rol": rol,
            "proveedor": datos.proveedor_auth,
        },
    ).scalar_one()

    sesion.execute(
        text("insert into identidad.consentimientos (usuario_id, tipo, version_documento) values (:u, 'aviso_privacidad', :v)"),
        {"u": usuario_id, "v": obtener_configuracion().aviso_privacidad_version},
    )

    empresa_id = None
    if datos.tipo == "estudiante":
        e = datos.estudiante
        sesion.execute(
            text(
                """insert into perfil.estudiantes (usuario_id, institucion, carrera, semestre, es_egresado, fecha_nacimiento)
                   values (:u, :inst, :car, :sem, :egr, :nac)"""
            ),
            {"u": usuario_id, "inst": e.institucion, "car": e.carrera, "sem": e.semestre, "egr": e.es_egresado, "nac": e.fecha_nacimiento},
        )
        sesion.execute(text("insert into perfil.perfiles (estudiante_id) values (:u)"), {"u": usuario_id})
    else:
        emp = datos.empresa
        empresa_id = sesion.execute(
            text(
                """insert into vacantes.empresas (nombre, nombre_normalizado, sitio_web, ubicacion, descripcion, sector, tamano)
                   values (:n, :nn, :w, :ub, :d, cast(:sec as vacantes.sector_empresa), cast(:tam as vacantes.tamano_empresa))
                   returning id"""
            ),
            {"n": emp.nombre, "nn": normalizar(emp.nombre), "w": str(emp.sitio_web) if emp.sitio_web else None, "ub": emp.ubicacion,
             "d": emp.descripcion, "sec": emp.sector, "tam": emp.tamano},
        ).scalar_one()
        sesion.execute(
            text("insert into vacantes.empresa_miembros (empresa_id, usuario_id, cargo) values (:e, :u, :c)"),
            {"e": empresa_id, "u": usuario_id, "c": emp.cargo},
        )

    registrar_evento(
        sesion,
        actor_id=usuario_id,
        actor_rol=rol,
        accion="registro",
        entidad="usuario",
        entidad_id=usuario_id,
        detalle={"tipo": datos.tipo, "proveedor": datos.proveedor_auth},
    )
    sesion.commit()
    return {"usuario_id": str(usuario_id), "rol": rol, "empresa_id": str(empresa_id) if empresa_id else None}
