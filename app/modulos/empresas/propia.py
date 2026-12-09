"""La empresa consulta y edita sus propios datos."""
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.auditoria import registrar_evento
from app.core.cuenta import Cuenta
from app.core.texto import normalizar
from app.modulos.empresas.esquemas import PerfilEmpresa
from app.modulos.empresas.logo import url as logo_url
from app.modulos.empresas.opciones import etiquetas
from app.modulos.vacantes.empresa import empresa_de


def ver(sesion: Session, cuenta: Cuenta) -> dict:
    eid = empresa_de(sesion, cuenta)
    fila = sesion.execute(
        text("""select id, nombre, sitio_web, ubicacion, descripcion, sector::text as sector, tamano::text as tamano,
                       verificada, estado::text as estado, creado_en, logo_actualizado_en
                from vacantes.empresas where id = :id"""), {"id": eid}
    ).mappings().one()
    miembros = sesion.execute(
        text("""select u.nombre, u.correo, m.cargo from vacantes.empresa_miembros m
                join identidad.usuarios u on u.id = m.usuario_id where m.empresa_id = :id order by m.creado_en"""), {"id": eid}
    ).mappings().all()
    datos = dict(fila)
    datos["logo_url"] = logo_url(datos["id"], datos.pop("logo_actualizado_en"))
    return {**etiquetas(datos), "miembros": [dict(m) for m in miembros]}


def editar(sesion: Session, cuenta: Cuenta, datos: PerfilEmpresa) -> dict:
    eid = empresa_de(sesion, cuenta)
    sesion.execute(
        text("""update vacantes.empresas set nombre = :n, nombre_normalizado = :nn, sitio_web = :w, ubicacion = :u, descripcion = :d,
                       sector = cast(:sec as vacantes.sector_empresa), tamano = cast(:tam as vacantes.tamano_empresa)
                where id = :id"""),
        {"n": datos.nombre, "nn": normalizar(datos.nombre), "w": str(datos.sitio_web) if datos.sitio_web else None,
         "u": datos.ubicacion, "d": datos.descripcion, "sec": datos.sector, "tam": datos.tamano, "id": eid},
    )
    registrar_evento(sesion, actor_id=cuenta.id, actor_rol=cuenta.rol, accion="editar_empresa", entidad="empresa", entidad_id=eid)
    sesion.commit()
    return ver(sesion, cuenta)
