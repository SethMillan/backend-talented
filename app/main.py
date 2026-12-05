"""Punto de entrada de la API de Talented."""
from fastapi import FastAPI

from app.core.config import obtener_configuracion
from app.modulos.catalogo.router import router as router_catalogo
from app.modulos.identidad.router import router as router_identidad
from app.modulos.perfil.router import router as router_perfil
from app.modulos.salud.router import router as router_salud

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
