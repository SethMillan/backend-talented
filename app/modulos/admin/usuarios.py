"""Usuarios y empresas desde el panel de administración."""
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.auditoria import registrar_evento
from app.core.cuenta import Cuenta
from app.core.texto import normalizar

# Perfil completo: 8 secciones, cada una vale 12.5 %
SECCIONES_PERFIL = """
  (case when e.institucion is not null and e.carrera is not null then 1 else 0 end
 + case when coalesce(p.resumen, '') <> '' then 1 else 0 end
 + case when exists (select 1 from perfil.estudios x where x.perfil_id = p.id) then 1 else 0 end
 + case when exists (select 1 from perfil.experiencias x where x.perfil_id = p.id) then 1 else 0 end
 + case when (select count(*) from perfil.perfil_habilidades x join catalogo.habilidades h on h.id = x.habilidad_id
              where x.perfil_id = p.id and h.categoria <> 'idioma') >= 3 then 1 else 0 end
 + case when exists (select 1 from perfil.perfil_habilidades x join catalogo.habilidades h on h.id = x.habilidad_id
                     where x.perfil_id = p.id and h.categoria = 'idioma') then 1 else 0 end
 + case when exists (select 1 from perfil.cv_archivos x where x.perfil_id = p.id) then 1 else 0 end
 + case when p.datos_revisados then 1 else 0 end) * 12.5"""

USUARIOS = f"""
  select u.id, u.nombre, u.correo, u.rol::text as rol, u.estado::text as estado,
         coalesce(u.proveedor_auth::text, 'sin_dato') as tipo_registro, u.creado_en, u.ultimo_acceso_en,
         case when p.id is not null then {SECCIONES_PERFIL} end as perfil_completo,
         emp.nombre as empresa
  from identidad.usuarios u
  left join perfil.estudiantes e on e.usuario_id = u.id
  left join perfil.perfiles p on p.estudiante_id = u.id
  left join vacantes.empresa_miembros m on m.usuario_id = u.id
  left join vacantes.empresas emp on emp.id = m.empresa_id
"""


def listar_usuarios(sesion: Session, *, rol: str | None, estado: str | None, q: str | None, perfil_minimo: float | None,
                    pagina: int, por_pagina: int) -> dict:
    cond, params = ["true"], {}
    if rol:
        cond.append("rol = :rol")
        params["rol"] = rol
    if estado:
        cond.append("estado = :estado")
        params["estado"] = estado
    if q:
        cond.append("(lower(coalesce(nombre, '')) like :q or lower(correo) like :q)")
        params["q"] = f"%{q.lower()}%"
    if perfil_minimo is not None:
        cond.append("perfil_completo >= :pm")
        params["pm"] = perfil_minimo
    where = " and ".join(cond)
    total = sesion.execute(text(f"select count(*) from ({USUARIOS}) x where {where}"), params).scalar_one()
    filas = sesion.execute(
        text(f"select * from ({USUARIOS}) x where {where} order by creado_en desc limit :lim offset :off"),
        {**params, "lim": por_pagina, "off": (pagina - 1) * por_pagina},
    ).mappings().all()
    return {"total": total, "pagina": pagina, "por_pagina": por_pagina,
            "usuarios": [{**dict(f), "perfil_completo": float(f["perfil_completo"]) if f["perfil_completo"] is not None else None} for f in filas]}


def ver_usuario(sesion: Session, usuario_id: UUID) -> dict:
    fila = sesion.execute(text(f"select * from ({USUARIOS}) x where id = :id"), {"id": usuario_id}).mappings().first()
    if fila is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "El usuario no existe")
    cuenta = {**dict(fila), "perfil_completo": float(fila["perfil_completo"]) if fila["perfil_completo"] is not None else None}
    extra: dict = {}
    if cuenta["rol"] == "estudiante":
        from app.modulos.perfil.servicio import leer_perfil

        try:
            extra["perfil"] = leer_perfil(sesion, usuario_id)
        except HTTPException:
            extra["perfil"] = None
        extra["cv_subidos"] = sesion.execute(
            text("select count(*) from perfil.cv_archivos c join perfil.perfiles p on p.id = c.perfil_id where p.estudiante_id = :u"),
            {"u": usuario_id}).scalar_one()
        extra["resenas"] = sesion.execute(text("select count(*) from reputacion.resenas where autor_id = :u"), {"u": usuario_id}).scalar_one()
    elif cuenta["rol"] == "reclutador":
        extra["empresa"] = sesion.execute(
            text("""select e.id, e.nombre, e.estado::text as estado, e.verificada, m.cargo from vacantes.empresa_miembros m
                    join vacantes.empresas e on e.id = m.empresa_id where m.usuario_id = :u"""), {"u": usuario_id}
        ).mappings().first()
    consentimientos = sesion.execute(
        text("select tipo::text as tipo, version_documento, otorgado_en from identidad.consentimientos where usuario_id = :u order by otorgado_en"),
        {"u": usuario_id},
    ).mappings().all()
    return {**cuenta, **extra, "consentimientos": [dict(c) for c in consentimientos]}


def cambiar_estado_usuario(sesion: Session, admin: Cuenta, usuario_id: UUID, estado: str, motivo: str) -> dict:
    if usuario_id == admin.id:
        raise HTTPException(422, "No puedes cambiar el estado de tu propia cuenta")
    antes = sesion.execute(text("select estado::text from identidad.usuarios where id = :id"), {"id": usuario_id}).scalar_one_or_none()
    if antes is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "El usuario no existe")
    if antes == "pendiente_borrado":
        raise HTTPException(status.HTTP_409_CONFLICT, "La cuenta está en proceso de eliminación")
    sesion.execute(text("update identidad.usuarios set estado = cast(:e as identidad.estado_usuario) where id = :id"),
                   {"e": estado, "id": usuario_id})
    registrar_evento(sesion, actor_id=admin.id, actor_rol=admin.rol, accion="admin_suspender_usuario" if estado == "suspendido" else "admin_reactivar_usuario",
                     entidad="usuario", entidad_id=usuario_id, motivo=motivo, detalle={"antes": antes})
    sesion.commit()
    return ver_usuario(sesion, usuario_id)


# ----- Empresas -----
EMPRESAS = """
  select e.id, e.nombre, e.sitio_web, e.ubicacion, e.sector::text as sector, e.tamano::text as tamano,
         e.estado::text as estado, e.verificada, e.creado_en,
         (select count(*) from vacantes.empresa_miembros m where m.empresa_id = e.id) as miembros,
         (select count(*) from vacantes.vacantes v where v.empresa_id = e.id) as vacantes_totales,
         (select count(*) from vacantes.vacantes v where v.empresa_id = e.id and v.estado = 'vigente') as vacantes_vigentes,
         (select count(*) from reputacion.resenas r where r.empresa_id = e.id and r.estado = 'publicada') as resenas,
         (select count(*) from reputacion.reportes_resena rp join reputacion.resenas r on r.id = rp.resena_id
           where r.empresa_id = e.id and rp.estado in ('abierto', 'aclaracion_solicitada')) as reportes_pendientes
  from vacantes.empresas e
"""


def listar_empresas(sesion: Session, *, estado: str | None, q: str | None, pagina: int, por_pagina: int) -> dict:
    cond, params = ["true"], {}
    if estado:
        cond.append("estado = :estado")
        params["estado"] = estado
    if q:
        cond.append("id in (select id from vacantes.empresas where nombre_normalizado like :q)")
        params["q"] = f"%{normalizar(q)}%"
    where = " and ".join(cond)
    total = sesion.execute(text(f"select count(*) from ({EMPRESAS}) x where {where}"), params).scalar_one()
    filas = sesion.execute(text(f"select * from ({EMPRESAS}) x where {where} order by nombre limit :lim offset :off"),
                           {**params, "lim": por_pagina, "off": (pagina - 1) * por_pagina}).mappings().all()
    return {"total": total, "pagina": pagina, "por_pagina": por_pagina, "empresas": [dict(f) for f in filas]}


def _empresa(sesion: Session, empresa_id: UUID) -> dict:
    fila = sesion.execute(text(f"select * from ({EMPRESAS}) x where id = :id"), {"id": empresa_id}).mappings().first()
    if fila is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "La empresa no existe")
    return dict(fila)


def actualizar_empresa(sesion: Session, admin: Cuenta, empresa_id: UUID, *, estado: str | None = None,
                       verificada: bool | None = None, motivo: str) -> dict:
    antes = _empresa(sesion, empresa_id)
    if estado is not None:
        sesion.execute(text("update vacantes.empresas set estado = cast(:e as vacantes.estado_empresa) where id = :id"),
                       {"e": estado, "id": empresa_id})
        accion = "admin_suspender_empresa" if estado == "suspendida" else "admin_reactivar_empresa"
        detalle = {"antes": antes["estado"]}
    else:
        sesion.execute(text("update vacantes.empresas set verificada = :v where id = :id"), {"v": verificada, "id": empresa_id})
        accion, detalle = "admin_verificar_empresa", {"verificada": verificada}
    registrar_evento(sesion, actor_id=admin.id, actor_rol=admin.rol, accion=accion, entidad="empresa", entidad_id=empresa_id,
                     motivo=motivo, detalle=detalle)
    sesion.commit()
    return _empresa(sesion, empresa_id)
