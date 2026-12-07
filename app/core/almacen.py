"""Almacenamiento de archivos en disco local (volumen de Docker).

Las rutas se guardan en la base como `storage_key` relativo; nunca se usa el nombre original
del usuario para construir la ruta, así no hay forma de escribir fuera de la carpeta.
"""
from pathlib import Path

from app.core.config import obtener_configuracion


def _raiz() -> Path:
    raiz = Path(obtener_configuracion().almacen_dir).resolve()
    raiz.mkdir(parents=True, exist_ok=True)
    return raiz


def ruta(storage_key: str) -> Path:
    destino = (_raiz() / storage_key).resolve()
    if _raiz() not in destino.parents:
        raise ValueError("Ruta fuera del almacén")
    return destino


def guardar(storage_key: str, contenido: bytes) -> None:
    destino = ruta(storage_key)
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_bytes(contenido)


def borrar(storage_key: str) -> None:
    ruta(storage_key).unlink(missing_ok=True)
