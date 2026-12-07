"""Arma el contenido de un CV adaptado a partir del perfil, las insignias y (opcional) una vacante.

Regla principal: el CV solo usa datos que el estudiante ya tiene en su perfil. Adaptar significa
ordenar y resaltar lo que pide la vacante, nunca inventar experiencia o habilidades.
"""
from datetime import date
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.texto import normalizar
from app.modulos.aprendizaje.insignias import de_usuario as insignias_de
from app.modulos.perfil.extraccion import _patron, _terminos_catalogo
from app.modulos.perfil.servicio import leer_perfil
from app.modulos.vacantes.comun import habilidades_de

MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]


def _fecha(d: date | None) -> str | None:
    return f"{MESES[d.month - 1]} {d.year}" if d else None


def periodo(inicio: date | None, fin: date | None, en_curso: bool = False) -> str | None:
    """'ago 2021 – actualidad', 'ene 2025 – jun 2025' o solo 'ene 2024' si no hay fin y no sigue en curso."""
    final = "actualidad" if en_curso else _fecha(fin)
    if inicio and final:
        return f"{_fecha(inicio)} – {final}"
    return _fecha(inicio) or (final.capitalize() if final else None)


def _vacante(sesion: Session, vacante_id: UUID) -> dict:
    fila = sesion.execute(
        text("""select v.id, v.titulo, e.nombre as empresa from vacantes.vacantes v
                left join vacantes.empresas e on e.id = v.empresa_id where v.id = :v"""),
        {"v": vacante_id},
    ).mappings().first()
    if fila is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "La vacante no existe")
    return {**dict(fila), "habilidades": habilidades_de(sesion, vacante_id)}


def _menciones(texto: str, terminos: list, buscadas: set[str]) -> int:
    """Cuántas de las habilidades buscadas aparecen en el texto."""
    n = normalizar(texto)
    vistas = {hid for termino, hid, _, _ in terminos if hid in buscadas and len(termino) > 2 and _patron(termino).search(n)}
    return len(vistas)


def generar(sesion: Session, usuario_id: UUID, vacante_id: UUID | None) -> dict:
    perfil = leer_perfil(sesion, usuario_id)
    vacante = _vacante(sesion, vacante_id) if vacante_id else None
    pedidas = {str(h["id"]) for h in vacante["habilidades"]} if vacante else set()
    terminos = _terminos_catalogo(sesion) if pedidas else []

    insignias = insignias_de(sesion, usuario_id)
    acreditadas = {str(i["habilidad_id"]) for i in insignias}

    def habilidad(h: dict) -> dict:
        return {"nombre": h["nombre"], "nivel": h.get("nivel_texto"), "relevante": str(h["id"]) in pedidas,
                "acreditada": str(h["id"]) in acreditadas}

    # Habilidades: primero las que pide la vacante, luego las acreditadas con insignia, luego el resto
    habilidades = sorted((habilidad(h) for h in perfil["habilidades"]),
                         key=lambda h: (not h["relevante"], not h["acreditada"], h["nombre"]))
    idiomas = sorted((habilidad(h) for h in perfil["idiomas"]), key=lambda h: (not h["relevante"], h["nombre"]))

    experiencia = []
    for x in perfil["experiencias"]:
        texto = " ".join(filter(None, [x["puesto"], x["descripcion"], x["organizacion"]]))
        menciones = _menciones(texto, terminos, pedidas) if pedidas else 0
        experiencia.append(({"organizacion": x["organizacion"], "puesto": x["puesto"], "tipo": x["tipo"],
                             "periodo": periodo(x["fecha_inicio"], x["fecha_fin"]), "descripcion": x["descripcion"],
                             "relevante": menciones > 0}, menciones, x["fecha_inicio"] or date.min))
    # Las experiencias que mencionan lo que pide la vacante van primero; después, las más recientes
    experiencia.sort(key=lambda t: (-t[1], -t[2].toordinal()))

    formacion = [{"institucion": e["institucion"], "titulo": e["titulo"],
                  "periodo": periodo(e["fecha_inicio"], e["fecha_fin"], e["en_curso"])} for e in perfil["estudios"]]
    if perfil.get("institucion") and not any(normalizar(f["institucion"]) == normalizar(perfil["institucion"]) for f in formacion):
        formacion.insert(0, {"institucion": perfil["institucion"], "titulo": perfil.get("carrera"),
                             "periodo": "Egresado" if perfil.get("es_egresado") else (f"{perfil['semestre']}.º semestre" if perfil.get("semestre") else None)})

    return {
        "datos": {"nombre": perfil.get("nombre"), "correo": perfil.get("correo"), "ubicacion": None},
        "resumen": _resumen(perfil, habilidades, insignias, vacante),
        "formacion": formacion,
        "experiencia": [t[0] for t in experiencia],
        "habilidades": habilidades,
        "idiomas": idiomas,
        "insignias": [{"habilidad": i["habilidad"], "curso": i["curso"], "resultado": i["resultado"],
                       "fecha": i["emitida_en"].date() if i["emitida_en"] else None,
                       "codigo_verificacion": i["codigo_verificacion"] if i["publica"] else None} for i in insignias],
        "vacante": {"id": vacante["id"], "titulo": vacante["titulo"], "empresa": vacante["empresa"]} if vacante else None,
    }


def _resumen(perfil: dict, habilidades: list[dict], insignias: list[dict], vacante: dict | None) -> str:
    """Un resumen hecho solo con datos del perfil; si el estudiante ya escribió uno, se respeta."""
    if perfil.get("resumen"):
        return perfil["resumen"]
    partes = []
    carrera, institucion = perfil.get("carrera"), perfil.get("institucion")
    if carrera:
        estado = "Egresado de" if perfil.get("es_egresado") else "Estudiante de"
        partes.append(f"{estado} {carrera}" + (f" en {institucion}" if institucion else "") + ".")
    destacadas = [h["nombre"] for h in habilidades if h["relevante"]][:5] or [h["nombre"] for h in habilidades][:5]
    if destacadas:
        partes.append(f"Conocimientos en {', '.join(destacadas[:-1]) + ' y ' + destacadas[-1] if len(destacadas) > 1 else destacadas[0]}.")
    if insignias:
        partes.append(f"Cuenta con {len(insignias)} insignia(s) de dominio verificadas en Talented.")
    if vacante:
        partes.append(f"Interesado en la vacante de {vacante['titulo']}" + (f" en {vacante['empresa']}." if vacante["empresa"] else "."))
    return " ".join(partes)
