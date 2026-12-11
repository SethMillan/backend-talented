"""Punto de entrada de la API de Talented."""
from fastapi import FastAPI

from app.core.config import obtener_configuracion
from app.modulos.admin.router import router as router_admin
from app.modulos.aprendizaje.router import router as router_insignias
from app.modulos.aprendizaje.router_integracion import router as router_integracion_cursos
from app.modulos.autoconocimiento.router import router as router_autoconocimiento
from app.modulos.catalogo.router import router as router_catalogo
from app.modulos.cv_adaptado.router import router as router_cv_adaptado
from app.modulos.empresas.router import router as router_empresas
from app.modulos.identidad.router import router as router_identidad
from app.modulos.matching.router import router as router_coincidencias
from app.modulos.perfil.router import router as router_perfil
from app.modulos.salud.router import router as router_salud
from app.modulos.vacantes.router import router as router_vacantes
from app.modulos.vacantes.router_empresa import router as router_empresa_vacantes
from app.modulos.vacantes.router_candidatos import router as router_candidatos
from app.modulos.vacantes.router_importacion import router as router_importaciones
from app.modulos.vacantes.router_postulaciones import router as router_postulaciones

configuracion = obtener_configuracion()

app = FastAPI(
    title=configuracion.nombre_app,
    description="API del MVP de Talented: perfil, CV, vacantes, coincidencias y administración.",
    version="0.1.0",
)

app.include_router(router_salud)
app.include_router(router_identidad)
app.include_router(router_perfil)
app.include_router(router_catalogo)
app.include_router(router_empresa_vacantes)
app.include_router(router_candidatos)
app.include_router(router_postulaciones)
app.include_router(router_vacantes)
app.include_router(router_importaciones)
app.include_router(router_coincidencias)
app.include_router(router_integracion_cursos)
app.include_router(router_insignias)
app.include_router(router_cv_adaptado)
app.include_router(router_empresas)
app.include_router(router_admin)
app.include_router(router_autoconocimiento)
