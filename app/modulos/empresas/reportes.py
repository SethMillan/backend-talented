"""Reportes de reseñas. Los atiende un administrador en la moderación."""
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.auditoria import registrar_evento
from app.core.cuenta import Cuenta
from app.modulos.empresas.esquemas import Reporte

COLUMNAS = """rp.id, rp.resena_id, emp.nombre as empresa, rp.motivo, rp.estado::text as estado, rp.resolucion,
    rp.creado_en, rp.resuelto_en"""


def reportar(sesion: Session, cuenta: Cuenta, resena_id: UUID, datos: Reporte) -> dict:
    resena = sesion.execute(
        text("select autor_id, estado::text as estado from reputacion.resenas where id = :id"), {"id": resena_id}
    ).mappings().first()
    if resena is None or resena["estado"] != "publicada":
        raise HTTPException(status.HTTP_404_NOT_FOUND, "La reseña no existe o ya no está publicada")
    if resena["autor_id"] == cuenta.id:
        raise HTTPException(422, "No puedes reportar tu propia reseña; puedes editarla o borrarla")
    abierto = sesion.execute(
        text("""select 1 from reputacion.reportes_resena where resena_id = :r and reportado_por = :u
                and estado in ('abierto', 'aclaracion_solicitada')"""),
        {"r": resena_id, "u": cuenta.id},
    ).first()
    if abierto:
        raise HTTPException(status.HTTP_409_CONFLICT, "Ya reportaste esta reseña; la está revisando un moderador")
    rid = sesion.execute(
        text("insert into reputacion.reportes_resena (resena_id, reportado_por, motivo) values (:r, :u, :m) returning id"),
        {"r": resena_id, "u": cuenta.id, "m": f"[{datos.categoria}] {datos.detalle.strip()}"},
    ).scalar_one()
    registrar_evento(sesion, actor_id=cuenta.id, actor_rol=cuenta.rol, accion="reportar_resena", entidad="resena",
                     entidad_id=resena_id, detalle={"reporte_id": str(rid), "categoria": datos.categoria})
    sesion.commit()
    return _uno(sesion, rid)


def _uno(sesion: Session, reporte_id: UUID) -> dict:
    return dict(sesion.execute(
        text(f"""select {COLUMNAS} from reputacion.reportes_resena rp
                 join reputacion.resenas r on r.id = rp.resena_id join vacantes.empresas emp on emp.id = r.empresa_id
                 where rp.id = :id"""),
        {"id": reporte_id},
    ).mappings().one())


def mios(sesion: Session, cuenta: Cuenta) -> list[dict]:
    filas = sesion.execute(
        text(f"""select {COLUMNAS} from reputacion.reportes_resena rp
                 join reputacion.resenas r on r.id = rp.resena_id join vacantes.empresas emp on emp.id = r.empresa_id
                 where rp.reportado_por = :u order by rp.creado_en desc"""),
        {"u": cuenta.id},
    ).mappings().all()
    return [dict(f) for f in filas]
