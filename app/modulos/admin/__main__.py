"""Comandos de administración desde la consola.

    python -m app.modulos.admin promover correo@dominio.com
    python -m app.modulos.admin degradar correo@dominio.com estudiante|reclutador

La cuenta debe estar registrada. El cambio queda en la bitácora de auditoría.
"""
import sys

from sqlalchemy import text

from app.core.auditoria import registrar_evento
from app.core.db import SesionLocal


def cambiar_rol(correo: str, rol: str) -> None:
    with SesionLocal() as sesion:
        fila = sesion.execute(
            text("update identidad.usuarios set rol = cast(:r as identidad.rol_usuario) where correo = :c returning id"),
            {"r": rol, "c": correo},
        ).first()
        if fila is None:
            sys.exit(f"No hay una cuenta registrada con el correo {correo}")
        registrar_evento(sesion, accion="cambiar_rol", entidad="usuario", entidad_id=fila[0],
                         motivo="Cambio desde la consola", detalle={"rol": rol, "origen": "consola"})
        sesion.commit()
        print(f"{correo} ahora es {rol}")


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "promover":
        cambiar_rol(sys.argv[2], "administrador")
    elif len(sys.argv) == 4 and sys.argv[1] == "degradar" and sys.argv[3] in ("estudiante", "reclutador"):
        cambiar_rol(sys.argv[2], sys.argv[3])
    else:
        sys.exit(__doc__)
