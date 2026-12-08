"""Rutas del panel de administración (solo rol administrador)."""
from datetime import datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.cuenta import Cuenta
from app.core.db import obtener_sesion
from app.modulos.admin import auditoria
from app.modulos.admin import cursos as adm_cursos
from app.modulos.admin import metricas, moderacion
from app.modulos.admin import usuarios as adm_usuarios
from app.modulos.admin import vacantes as adm_vacantes
from app.modulos.admin.comun import Motivo, solo_admin

router = APIRouter(prefix="/admin", tags=["administración"])


@router.get("/metricas")
def panel_metricas(_: Cuenta = Depends(solo_admin), sesion: Session = Depends(obtener_sesion)):
    """Usuarios, empresas, vacantes, perfiles, coincidencias, insignias y reseñas en una sola respuesta."""
    return metricas.obtener(sesion)


# ----- Vacantes -----
class CambioEstadoVacante(Motivo):
    estado: Literal["vigente", "pausada", "vencida", "retirada"]


@router.get("/vacantes")
def revisar_vacantes(
    estado: Literal["vigente", "pausada", "vencida", "retirada"] | None = None,
    fuente: str | None = Query(default=None, max_length=40, examples=["Adzuna"]),
    empresa_id: UUID | None = None,
    q: str | None = Query(default=None, max_length=100),
    pagina: int = Query(default=1, ge=1),
    por_pagina: int = Query(default=20, ge=1, le=100),
    _: Cuenta = Depends(solo_admin),
    sesion: Session = Depends(obtener_sesion),
):
    """Todas las vacantes, en cualquier estado y de cualquier fuente."""
    return adm_vacantes.listar(sesion, estado=estado, fuente=fuente, empresa_id=empresa_id, q=q, pagina=pagina, por_pagina=por_pagina)


@router.get("/vacantes/{vacante_id}")
def ver_vacante_admin(vacante_id: UUID, _: Cuenta = Depends(solo_admin), sesion: Session = Depends(obtener_sesion)):
    """Detalle completo con los datos de la empresa y quién la publicó."""
    return adm_vacantes.detalle(sesion, vacante_id)


@router.patch("/vacantes/{vacante_id}/estado")
def cambiar_estado_vacante_admin(vacante_id: UUID, cambio: CambioEstadoVacante, cuenta: Cuenta = Depends(solo_admin), sesion: Session = Depends(obtener_sesion)):
    """Pausar, reactivar, marcar como vencida o retirar una vacante (queda en la bitácora con el motivo)."""
    return adm_vacantes.cambiar_estado(sesion, cuenta, vacante_id, cambio.estado, cambio.motivo)


@router.delete("/vacantes/{vacante_id}", status_code=status.HTTP_204_NO_CONTENT)
def eliminar_vacante_admin(vacante_id: UUID, datos: Motivo, cuenta: Cuenta = Depends(solo_admin), sesion: Session = Depends(obtener_sesion)):
    """Elimina la vacante y sus coincidencias. Para ocultarla sin borrar, mejor usar el estado 'retirada'."""
    adm_vacantes.eliminar(sesion, cuenta, vacante_id, datos.motivo)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/vacantes/{vacante_id}/candidatos")
def candidatos_de_vacante(
    vacante_id: UUID,
    minimo: float = Query(default=0, ge=0, le=100),
    limite: int = Query(default=50, ge=1, le=200),
    _: Cuenta = Depends(solo_admin),
    sesion: Session = Depends(obtener_sesion),
):
    """Estudiantes ordenados por coincidencia con la vacante."""
    return adm_vacantes.candidatos(sesion, vacante_id, minimo=minimo, limite=limite)


# ----- Usuarios -----
class CambioEstadoUsuario(Motivo):
    estado: Literal["activo", "suspendido"]


@router.get("/usuarios")
def listar_usuarios(
    rol: Literal["estudiante", "reclutador", "administrador"] | None = None,
    estado: Literal["activo", "suspendido", "pendiente_borrado"] | None = Query(default=None, description="'suspendido' para ver las cuentas suspendidas"),
    q: str | None = Query(default=None, max_length=100, description="Nombre o correo"),
    perfil_minimo: float | None = Query(default=None, ge=0, le=100, description="% mínimo de perfil completo"),
    pagina: int = Query(default=1, ge=1),
    por_pagina: int = Query(default=20, ge=1, le=100),
    _: Cuenta = Depends(solo_admin),
    sesion: Session = Depends(obtener_sesion),
):
    """Nombre, correo, rol, tipo de registro (Google o correo), estado, % de perfil completo y empresa."""
    return adm_usuarios.listar_usuarios(sesion, rol=rol, estado=estado, q=q, perfil_minimo=perfil_minimo, pagina=pagina, por_pagina=por_pagina)


@router.get("/usuarios/{usuario_id}")
def ver_usuario(usuario_id: UUID, _: Cuenta = Depends(solo_admin), sesion: Session = Depends(obtener_sesion)):
    """Perfil completo del usuario (estudiante: perfil, CV y reseñas; empresa: sus datos) y sus consentimientos."""
    return adm_usuarios.ver_usuario(sesion, usuario_id)


@router.patch("/usuarios/{usuario_id}/estado")
def cambiar_estado_usuario(usuario_id: UUID, cambio: CambioEstadoUsuario, cuenta: Cuenta = Depends(solo_admin), sesion: Session = Depends(obtener_sesion)):
    """Suspender o reactivar una cuenta. Una cuenta suspendida no puede usar la API (403)."""
    return adm_usuarios.cambiar_estado_usuario(sesion, cuenta, usuario_id, cambio.estado, cambio.motivo)


# ----- Empresas -----
class CambioEstadoEmpresa(Motivo):
    estado: Literal["activa", "suspendida"]


class Verificacion(Motivo):
    verificada: bool


@router.get("/empresas")
def listar_empresas_admin(
    estado: Literal["activa", "suspendida"] | None = None,
    q: str | None = Query(default=None, max_length=100),
    pagina: int = Query(default=1, ge=1),
    por_pagina: int = Query(default=20, ge=1, le=100),
    _: Cuenta = Depends(solo_admin),
    sesion: Session = Depends(obtener_sesion),
):
    """Empresas con miembros, vacantes, reseñas y reportes pendientes."""
    return adm_usuarios.listar_empresas(sesion, estado=estado, q=q, pagina=pagina, por_pagina=por_pagina)


@router.patch("/empresas/{empresa_id}/estado")
def cambiar_estado_empresa(empresa_id: UUID, cambio: CambioEstadoEmpresa, cuenta: Cuenta = Depends(solo_admin), sesion: Session = Depends(obtener_sesion)):
    """Suspender una empresa oculta sus vacantes y le impide publicar o editar."""
    return adm_usuarios.actualizar_empresa(sesion, cuenta, empresa_id, estado=cambio.estado, motivo=cambio.motivo)


@router.patch("/empresas/{empresa_id}/verificacion")
def verificar_empresa(empresa_id: UUID, datos: Verificacion, cuenta: Cuenta = Depends(solo_admin), sesion: Session = Depends(obtener_sesion)):
    """Marca la empresa como verificada (se muestra en el directorio y en el detalle de sus vacantes)."""
    return adm_usuarios.actualizar_empresa(sesion, cuenta, empresa_id, verificada=datos.verificada, motivo=datos.motivo)


# ----- Moderación de reseñas -----
class Decision(BaseModel):
    accion: Literal["pedir_aclaracion", "mantener", "eliminar"]
    mensaje: str = Field(min_length=5, max_length=1000, description="Pregunta para el autor o justificación de la decisión")


@router.get("/moderacion/reportes")
def reportes_por_moderar(
    estado: Literal["abierto", "aclaracion_solicitada", "mantenida", "eliminada"] | None = Query(default=None, description="Sin estado: los pendientes"),
    pagina: int = Query(default=1, ge=1),
    por_pagina: int = Query(default=20, ge=1, le=100),
    _: Cuenta = Depends(solo_admin),
    sesion: Session = Depends(obtener_sesion),
):
    """Reportes con la reseña completa, su autor, la empresa y quién reportó."""
    return moderacion.listar(sesion, estado=estado, pagina=pagina, por_pagina=por_pagina)


@router.post("/moderacion/reportes/{reporte_id}/decision")
def decidir_reporte(reporte_id: UUID, decision: Decision, cuenta: Cuenta = Depends(solo_admin), sesion: Session = Depends(obtener_sesion)):
    """pedir_aclaracion: el autor recibe la pregunta. mantener o eliminar: resuelve todos los reportes pendientes de esa reseña."""
    return moderacion.decidir(sesion, cuenta, reporte_id, decision.accion, decision.mensaje)


# ----- Cursos de IA -----
class CambioEstadoCurso(Motivo):
    estado: Literal["activo", "retirado"]


@router.get("/cursos")
def cursos_admin(
    estado: Literal["activo", "retirado"] | None = None,
    habilidad_id: UUID | None = None,
    _: Cuenta = Depends(solo_admin),
    sesion: Session = Depends(obtener_sesion),
):
    """Cursos generados con IA por el servicio externo, con insignias emitidas y resultado promedio."""
    return adm_cursos.listar(sesion, estado=estado, habilidad_id=habilidad_id)


@router.patch("/cursos/{curso_id}/estado")
def cambiar_estado_curso(curso_id: UUID, cambio: CambioEstadoCurso, cuenta: Cuenta = Depends(solo_admin), sesion: Session = Depends(obtener_sesion)):
    """Retirar un curso impide emitir nuevas insignias y lo quita de las sugerencias; las insignias ya emitidas se conservan."""
    return adm_cursos.cambiar_estado(sesion, cuenta, curso_id, cambio.estado, cambio.motivo)


# ----- Auditoría -----
@router.get("/auditoria")
def bitacora(
    accion: str | None = Query(default=None, max_length=60, description="Prefijo de la acción, p. ej. 'admin_' o 'registro'"),
    entidad: str | None = Query(default=None, max_length=40, examples=["vacante"]),
    entidad_id: UUID | None = None,
    actor: str | None = Query(default=None, max_length=100, description="Correo (o parte) de quien hizo la acción"),
    desde: datetime | None = None,
    hasta: datetime | None = None,
    pagina: int = Query(default=1, ge=1),
    por_pagina: int = Query(default=50, ge=1, le=200),
    _: Cuenta = Depends(solo_admin),
    sesion: Session = Depends(obtener_sesion),
):
    """Bitácora de auditoría, de lo más reciente a lo más antiguo. Es de solo inserción: nadie puede editarla."""
    return auditoria.listar(sesion, accion=accion, entidad=entidad, entidad_id=entidad_id, actor=actor,
                            desde=desde, hasta=hasta, pagina=pagina, por_pagina=por_pagina)


@router.get("/auditoria/acciones")
def acciones_auditadas(_: Cuenta = Depends(solo_admin), sesion: Session = Depends(obtener_sesion)):
    """Acciones registradas y cuántas veces ocurrieron."""
    return auditoria.acciones(sesion)
