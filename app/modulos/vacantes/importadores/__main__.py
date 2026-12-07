"""Uso desde consola o un cron: python -m app.modulos.vacantes.importadores adzuna [paginas]"""
import sys

from app.core.db import SesionLocal
from app.modulos.vacantes.importadores.servicio import IMPORTADORES, importar

if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in IMPORTADORES:
        sys.exit(f"Uso: python -m app.modulos.vacantes.importadores {{{'|'.join(IMPORTADORES)}}} [paginas]")
    with SesionLocal() as sesion:
        print(importar(sesion, sys.argv[1], paginas=int(sys.argv[2]) if len(sys.argv) > 2 else 1, actor_rol="administrador"))
