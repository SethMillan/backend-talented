"""Importador de Adzuna (https://developer.adzuna.com), país 'mx'. Requiere ADZUNA_APP_ID y ADZUNA_APP_KEY."""
from datetime import datetime

import httpx

from app.core.config import obtener_configuracion
from app.modulos.vacantes.importadores.comun import VacanteExterna

URL = "https://api.adzuna.com/v1/api/jobs/mx/search/{pagina}"


def configurado() -> bool:
    c = obtener_configuracion()
    return bool(c.adzuna_app_id and c.adzuna_app_key)


def _a_vacante(r: dict) -> VacanteExterna:
    area = (r.get("location") or {}).get("area") or []
    # area viene como ["México", "Jalisco", "Guadalajara"]; se pasa del más específico al más general
    ubicacion = ", ".join(reversed(area)) if area else (r.get("location") or {}).get("display_name")
    creada = r.get("created")
    return VacanteExterna(
        id_externo=str(r["id"]),
        titulo=r.get("title") or "",
        descripcion=r.get("description") or "",
        enlace=r.get("redirect_url") or "",
        empresa=(r.get("company") or {}).get("display_name"),
        ubicacion=ubicacion,
        publicada_en=datetime.fromisoformat(creada.replace("Z", "+00:00")) if creada else None,
    )


def obtener(terminos: list[str], paginas: int = 1, cliente: httpx.Client | None = None) -> list[VacanteExterna]:
    c = obtener_configuracion()
    propio = cliente is None
    cliente = cliente or httpx.Client(timeout=20)
    try:
        resultado: list[VacanteExterna] = []
        for termino in terminos:
            for pagina in range(1, paginas + 1):
                resp = cliente.get(
                    URL.format(pagina=pagina),
                    params={"app_id": c.adzuna_app_id, "app_key": c.adzuna_app_key, "what": termino,
                            "results_per_page": 50, "max_days_old": 30, "content-type": "application/json"},
                )
                resp.raise_for_status()
                datos = resp.json().get("results") or []
                resultado.extend(_a_vacante(r) for r in datos if r.get("id") and r.get("title"))
                if len(datos) < 50:
                    break
        return resultado
    finally:
        if propio:
            cliente.close()
