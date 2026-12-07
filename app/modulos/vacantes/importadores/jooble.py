"""Importador de Jooble (https://jooble.org/api/about). Requiere JOOBLE_API_KEY.

Jooble devuelve solo un fragmento de la descripción ('snippet'); el detalle completo está en el enlace.
La llave gratuita tiene un límite de peticiones, así que se usa una página por término por defecto.
"""
from datetime import datetime

import httpx

from app.core.config import obtener_configuracion
from app.modulos.vacantes.importadores.comun import VacanteExterna


def configurado() -> bool:
    return bool(obtener_configuracion().jooble_api_key)


def _fecha(valor: str | None) -> datetime | None:
    if not valor:
        return None
    try:
        return datetime.fromisoformat(valor.replace("Z", "+00:00"))
    except ValueError:
        return None


def _a_vacante(r: dict) -> VacanteExterna:
    return VacanteExterna(
        id_externo=str(r["id"]),
        titulo=r.get("title") or "",
        descripcion=r.get("snippet") or "",
        enlace=r.get("link") or "",
        empresa=r.get("company") or None,
        ubicacion=r.get("location") or None,
        publicada_en=_fecha(r.get("updated")),
    )


def obtener(terminos: list[str], paginas: int = 1, cliente: httpx.Client | None = None) -> list[VacanteExterna]:
    c = obtener_configuracion()
    propio = cliente is None
    cliente = cliente or httpx.Client(timeout=20)
    try:
        resultado: list[VacanteExterna] = []
        for termino in terminos:
            for pagina in range(1, paginas + 1):
                resp = cliente.post(f"{c.jooble_url.rstrip('/')}/{c.jooble_api_key}",
                                    json={"keywords": termino, "location": "", "page": str(pagina)})
                resp.raise_for_status()
                datos = resp.json().get("jobs") or []
                resultado.extend(_a_vacante(r) for r in datos if r.get("id") and r.get("title"))
                if not datos:
                    break
        return resultado
    finally:
        if propio:
            cliente.close()
