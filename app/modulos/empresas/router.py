"""Rutas de empresas: directorio público para cuentas registradas y edición de la empresa propia."""
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, File, Query, Response, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.cuenta import Cuenta, obtener_cuenta, requerir_rol
from app.core.db import obtener_sesion
from app.modulos.empresas import consulta, logo, propia, reportes, resenas
from app.modulos.empresas.esquemas import PerfilEmpresa, Reporte, Resena
from app.modulos.empresas.opciones import SECTORES, TAMANOS, Sector, Tamano

router = APIRouter(tags=["empresas"])


@router.get("/empresas")
def listar_empresas(
    q: str | None = Query(default=None, max_length=100, description="Nombre de la empresa"),
    ubicacion: str | None = Query(default=None, max_length=100),
    sector: Sector | None = None,
    tamano: Tamano | None = Query(default=None, description="micro, pequena, mediana o grande"),
    con_vacantes: bool = Query(default=False, description="Solo empresas con vacantes vigentes"),
    ordenar: Literal["calificacion", "vacantes", "nombre"] = "calificacion",
    pagina: int = Query(default=1, ge=1),
    por_pagina: int = Query(default=20, ge=1, le=50),
    _: Cuenta = Depends(obtener_cuenta),
    sesion: Session = Depends(obtener_sesion),
):
    """Empresas activas con su calificación promedio, promedios por categoría y vacantes vigentes."""
    return consulta.listar(sesion, q=q, ubicacion=ubicacion, con_vacantes=con_vacantes, ordenar=ordenar,
                           pagina=pagina, por_pagina=por_pagina, sector=sector, tamano=tamano)


@router.get("/empresas/opciones")
def opciones_empresa():
    """Sectores y tamaños válidos con su etiqueta, para los formularios y filtros del front (pública)."""
    return {"sectores": [{"valor": k, "etiqueta": v} for k, v in SECTORES.items()],
            "tamanos": [{"valor": k, "etiqueta": v} for k, v in TAMANOS.items()]}


@router.get("/empresas/{empresa_id}")
def ver_empresa(empresa_id: UUID, _: Cuenta = Depends(obtener_cuenta), sesion: Session = Depends(obtener_sesion)):
    """Detalle de la empresa con sus promedios y sus vacantes vigentes."""
    return consulta.detalle(sesion, empresa_id)


@router.get("/empresas/{empresa_id}/logo", response_class=Response, responses={200: {"content": {"image/webp": {}}}})
def logo_empresa(empresa_id: UUID, sesion: Session = Depends(obtener_sesion)):
    """Público (para usarlo directo en un <img>). Siempre es WebP de 256×256."""
    return Response(logo.archivo(sesion, empresa_id), media_type="image/webp",
                    headers={"Cache-Control": "public, max-age=86400", "X-Content-Type-Options": "nosniff"})


@router.put("/empresa/logo")
async def subir_logo(
    archivo: UploadFile = File(description="PNG, JPG o WebP de hasta 1 MB"),
    cuenta: Cuenta = Depends(requerir_rol("reclutador")),
    sesion: Session = Depends(obtener_sesion),
):
    """Sube o reemplaza el logo. Se reduce a 256×256, se convierte a WebP y se le quitan los metadatos."""
    return await logo.subir(sesion, cuenta, archivo)


@router.delete("/empresa/logo", status_code=status.HTTP_204_NO_CONTENT)
def quitar_logo(cuenta: Cuenta = Depends(requerir_rol("reclutador")), sesion: Session = Depends(obtener_sesion)):
    logo.quitar(sesion, cuenta)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/empresa/perfil")
def mi_empresa(cuenta: Cuenta = Depends(requerir_rol("reclutador")), sesion: Session = Depends(obtener_sesion)):
    return propia.ver(sesion, cuenta)


@router.put("/empresa/perfil")
def editar_mi_empresa(datos: PerfilEmpresa, cuenta: Cuenta = Depends(requerir_rol("reclutador")), sesion: Session = Depends(obtener_sesion)):
    """Actualiza nombre, sitio web, ubicación y descripción de la empresa."""
    return propia.editar(sesion, cuenta, datos)


# ----- Reseñas -----
solo_estudiante = requerir_rol("estudiante")


@router.get("/empresas/{empresa_id}/resenas")
def resenas_de_empresa(
    empresa_id: UUID,
    pagina: int = Query(default=1, ge=1),
    por_pagina: int = Query(default=20, ge=1, le=50),
    cuenta: Cuenta = Depends(obtener_cuenta),
    sesion: Session = Depends(obtener_sesion),
):
    """Reseñas publicadas, sin el nombre del autor (solo 'Estudiante de {carrera}')."""
    return resenas.de_empresa(sesion, cuenta, empresa_id, pagina, por_pagina)


@router.post("/empresas/{empresa_id}/resenas", status_code=status.HTTP_201_CREATED)
def resenar_empresa(empresa_id: UUID, datos: Resena, cuenta: Cuenta = Depends(solo_estudiante), sesion: Session = Depends(obtener_sesion)):
    """Una reseña por estudiante y empresa: cuatro categorías del 1 al 5 y un comentario opcional."""
    return resenas.crear(sesion, cuenta, empresa_id, datos)


@router.get("/resenas/reportes/mios")
def mis_reportes(cuenta: Cuenta = Depends(obtener_cuenta), sesion: Session = Depends(obtener_sesion)):
    """Reportes que hice y en qué estado están."""
    return reportes.mios(sesion, cuenta)


class RespuestaAclaracion(BaseModel):
    respuesta: str = Field(min_length=5, max_length=2000)


@router.get("/resenas/aclaraciones")
def aclaraciones_pendientes(cuenta: Cuenta = Depends(solo_estudiante), sesion: Session = Depends(obtener_sesion)):
    """Preguntas del moderador sobre mis reseñas reportadas."""
    from app.modulos.admin.moderacion import aclaraciones_pendientes as pendientes

    return pendientes(sesion, cuenta)


@router.post("/resenas/aclaraciones/{reporte_id}")
def responder_aclaracion(reporte_id: UUID, datos: RespuestaAclaracion, cuenta: Cuenta = Depends(solo_estudiante), sesion: Session = Depends(obtener_sesion)):
    from app.modulos.admin.moderacion import responder_aclaracion as responder

    return responder(sesion, cuenta, reporte_id, datos.respuesta)


@router.get("/resenas/mias")
def mis_resenas(cuenta: Cuenta = Depends(solo_estudiante), sesion: Session = Depends(obtener_sesion)):
    return resenas.mias(sesion, cuenta)


@router.put("/resenas/{resena_id}")
def editar_resena(resena_id: UUID, datos: Resena, cuenta: Cuenta = Depends(solo_estudiante), sesion: Session = Depends(obtener_sesion)):
    return resenas.editar(sesion, cuenta, resena_id, datos)


@router.delete("/resenas/{resena_id}", status_code=status.HTTP_204_NO_CONTENT)
def borrar_resena(resena_id: UUID, cuenta: Cuenta = Depends(solo_estudiante), sesion: Session = Depends(obtener_sesion)):
    resenas.borrar(sesion, cuenta, resena_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/resenas/{resena_id}/reportes", status_code=status.HTTP_201_CREATED)
def reportar_resena(resena_id: UUID, datos: Reporte, cuenta: Cuenta = Depends(obtener_cuenta), sesion: Session = Depends(obtener_sesion)):
    """Cualquier cuenta registrada (estudiante o empresa) puede reportar una reseña; la revisa un administrador."""
    return reportes.reportar(sesion, cuenta, resena_id, datos)
