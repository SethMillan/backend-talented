"""Lógica común de importación: normaliza, clasifica y guarda vacantes de fuentes externas.

Cada importador (Adzuna, Jooble) solo traduce la respuesta de su API a `VacanteExterna`.
"""
import html
import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import obtener_configuracion
from app.core.texto import normalizar
from app.modulos.perfil.extraccion import _patron, _terminos_catalogo
from app.modulos.vacantes.comun import guardar_habilidades, id_fuente


@dataclass
class VacanteExterna:
    id_externo: str
    titulo: str
    descripcion: str
    enlace: str
    empresa: str | None
    ubicacion: str | None  # texto libre: "Guadalajara, Jalisco"
    publicada_en: datetime | None


ESTADOS_MX = {
    "aguascalientes": "Aguascalientes", "ags": "Aguascalientes", "baja california sur": "Baja California Sur", "bcs": "Baja California Sur",
    "baja california": "Baja California", "bc": "Baja California", "campeche": "Campeche", "camp": "Campeche", "chiapas": "Chiapas",
    "chis": "Chiapas", "chihuahua": "Chihuahua", "chih": "Chihuahua", "ciudad de mexico": "Ciudad de México", "cdmx": "Ciudad de México",
    "distrito federal": "Ciudad de México", "df": "Ciudad de México", "coahuila": "Coahuila", "coah": "Coahuila", "colima": "Colima",
    "col": "Colima", "durango": "Durango", "dgo": "Durango", "estado de mexico": "Estado de México", "edomex": "Estado de México",
    "mex": "Estado de México", "guanajuato": "Guanajuato", "gto": "Guanajuato", "guerrero": "Guerrero", "gro": "Guerrero",
    "hidalgo": "Hidalgo", "hgo": "Hidalgo", "jalisco": "Jalisco", "jal": "Jalisco", "michoacan": "Michoacán", "mich": "Michoacán",
    "morelos": "Morelos", "mor": "Morelos", "nayarit": "Nayarit", "nay": "Nayarit", "nuevo leon": "Nuevo León", "nl": "Nuevo León",
    "oaxaca": "Oaxaca", "oax": "Oaxaca", "puebla": "Puebla", "pue": "Puebla", "queretaro": "Querétaro", "qro": "Querétaro",
    "quintana roo": "Quintana Roo", "q roo": "Quintana Roo", "qroo": "Quintana Roo", "san luis potosi": "San Luis Potosí", "slp": "San Luis Potosí",
    "sinaloa": "Sinaloa", "sin": "Sinaloa", "sonora": "Sonora", "son": "Sonora", "tabasco": "Tabasco", "tab": "Tabasco",
    "tamaulipas": "Tamaulipas", "tamps": "Tamaulipas", "tlaxcala": "Tlaxcala", "tlax": "Tlaxcala", "veracruz": "Veracruz",
    "ver": "Veracruz", "yucatan": "Yucatán", "yuc": "Yucatán", "zacatecas": "Zacatecas", "zac": "Zacatecas",
}
_NO_PARA_ESTUDIANTES = re.compile(r"\b(senior|sr|lead|lider|gerente|manager|director|jefe|head|coordinador|supervisor|principal|staff)\b")


def limpiar_html(texto: str | None) -> str:
    sin_etiquetas = re.sub(r"<[^>]+>", " ", texto or "")
    return re.sub(r"\s+", " ", html.unescape(sin_etiquetas)).strip()


def ubicar(ubicacion: str | None) -> tuple[str | None, str | None]:
    """'Guadalajara, Jal.' -> ('Jalisco', 'Guadalajara'). Busca el estado en las partes de la ubicación."""
    if not ubicacion:
        return None, None
    partes = [p.strip() for p in re.split(r"[,/|-]", ubicacion) if p.strip()]
    estado, ciudad = None, None
    for p in partes:
        clave = normalizar(p).strip(" .").replace(".", "")
        if clave in ("mexico", "mx", "republica mexicana"):
            continue
        if estado is None and clave in ESTADOS_MX:
            estado = ESTADOS_MX[clave]
        elif ciudad is None:
            ciudad = p[:100]
    if ciudad and normalizar(ciudad) in ("ciudad de mexico", "cdmx"):
        estado = estado or "Ciudad de México"
    return estado, ciudad


def clasificar(titulo: str, descripcion: str) -> tuple[str | None, str]:
    """(tipo, modalidad). tipo es None si la vacante no es para estudiantes o recién egresados."""
    t = normalizar(titulo)
    todo = normalizar(f"{titulo} {descripcion}")
    if _NO_PARA_ESTUDIANTES.search(t):
        return None, "presencial"
    if re.search(r"\bresidencia|residente\b", todo):
        tipo = "residencia"
    elif re.search(r"\b(practicante|practicas profesionales|becari[oa]|intern(ship)?|trainee|servicio social)\b", todo):
        tipo = "practicas"
    else:
        tipo = "primer_empleo"
    if re.search(r"\b(hibrido|hybrid|mixto)\b", todo):
        modalidad = "hibrido"
    elif re.search(r"\b(remoto|remote|home office|desde casa|teletrabajo)\b", todo):
        modalidad = "remoto"
    else:
        modalidad = "presencial"
    return tipo, modalidad


def detectar_habilidades(sesion: Session, texto: str, terminos=None) -> list[str]:
    """Ids de habilidades del catálogo mencionadas en el texto (sin términos de 1–2 letras)."""
    n = normalizar(texto)
    encontradas: dict[str, None] = {}
    for termino, hid, _, _ in terminos if terminos is not None else _terminos_catalogo(sesion):
        if len(termino) > 2 and hid not in encontradas and _patron(termino).search(n):
            encontradas[hid] = None
    return list(encontradas)


def _empresa(sesion: Session, nombre: str | None):
    if not nombre or not nombre.strip():
        return None
    nn = normalizar(nombre)
    eid = sesion.execute(text("select id from vacantes.empresas where nombre_normalizado = :n limit 1"), {"n": nn}).scalar_one_or_none()
    if eid is None:
        eid = sesion.execute(
            text("insert into vacantes.empresas (nombre, nombre_normalizado) values (:n, :nn) returning id"),
            {"n": nombre.strip()[:200], "nn": nn},
        ).scalar_one()
    return eid


def guardar(sesion: Session, fuente: str, vacantes: list[VacanteExterna]) -> dict:
    """Inserta o actualiza por (fuente, id_externo). Devuelve el conteo de nuevas, actualizadas y descartadas."""
    fid = id_fuente(sesion, fuente)
    dias = obtener_configuracion().importacion_dias_vigencia
    terminos = _terminos_catalogo(sesion)
    conteo = {"nuevas": 0, "actualizadas": 0, "descartadas": 0}
    vistos: set[str] = set()
    for x in vacantes:
        if x.id_externo in vistos or not x.enlace.startswith(("https://", "http://")):
            conteo["descartadas"] += 1
            continue
        vistos.add(x.id_externo)
        descripcion = limpiar_html(x.descripcion)
        tipo, modalidad = clasificar(x.titulo, descripcion)
        if tipo is None:
            conteo["descartadas"] += 1
            continue
        estado_mx, ciudad = ubicar(x.ubicacion)
        publicada = x.publicada_en or datetime.now(timezone.utc)
        fila = sesion.execute(
            text(
                """insert into vacantes.vacantes (fuente_id, empresa_id, id_externo, titulo, resumen, descripcion, enlace_aplicar,
                                                  estado_mx, ciudad, modalidad, tipo, publicada_en, vence_en)
                   values (:f, :e, :ext, :titulo, :resumen, :desc, :enlace, :estado_mx, :ciudad,
                           cast(:modalidad as vacantes.modalidad), cast(:tipo as vacantes.tipo_vacante), :pub, :vence)
                   on conflict (fuente_id, id_externo) do update set
                     titulo = excluded.titulo, resumen = excluded.resumen, descripcion = excluded.descripcion,
                     enlace_aplicar = excluded.enlace_aplicar, estado_mx = excluded.estado_mx, ciudad = excluded.ciudad,
                     modalidad = excluded.modalidad, tipo = excluded.tipo, vence_en = excluded.vence_en,
                     estado = case when vacantes.vacantes.estado = 'vencida' then 'vigente' else vacantes.vacantes.estado end
                   returning id, (xmax = 0) as nueva"""
            ),
            {
                "f": fid, "e": _empresa(sesion, x.empresa), "ext": x.id_externo[:200], "titulo": limpiar_html(x.titulo)[:200],
                "resumen": descripcion[:300] or None, "desc": descripcion[:8000] or None, "enlace": x.enlace[:500],
                "estado_mx": estado_mx, "ciudad": ciudad, "modalidad": modalidad, "tipo": tipo,
                "pub": publicada, "vence": publicada + timedelta(days=dias),
            },
        ).mappings().one()
        conteo["nuevas" if fila["nueva"] else "actualizadas"] += 1
        guardar_habilidades(
            sesion, fila["id"],
            [{"habilidad_id": h, "obligatoria": True, "nivel_minimo": None, "peso": 3}
             for h in detectar_habilidades(sesion, f"{x.titulo} {descripcion}", terminos)],
        )
    return conteo


def marcar_vencidas(sesion: Session) -> int:
    """Pasa a 'vencida' las vacantes cuya fecha de vencimiento ya pasó."""
    return sesion.execute(
        text("update vacantes.vacantes set estado = 'vencida' where estado in ('vigente', 'pausada') and vence_en < now()")
    ).rowcount
