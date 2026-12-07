"""Extracción de datos del CV en PDF con reglas (sin modelo de IA).

Pasos: texto del PDF -> secciones por encabezado -> habilidades e idiomas contra el catálogo.
Todo lo extraído se guarda con origen 'extraido_cv' para que el estudiante lo revise;
lo que el estudiante capturó a mano nunca se sobrescribe.
"""
import re
from dataclasses import dataclass, field
from io import BytesIO

from pypdf import PdfReader
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.texto import normalizar

VERSION_EXTRACTOR = "reglas-v1"

# Encabezados comunes en CVs en español e inglés (ya normalizados)
ENCABEZADOS = {
    "estudios": ["educacion", "formacion academica", "formacion", "estudios", "escolaridad", "education"],
    "experiencia": ["experiencia laboral", "experiencia profesional", "experiencia", "proyectos", "experience", "projects"],
    "habilidades": ["habilidades tecnicas", "habilidades", "competencias", "conocimientos", "aptitudes", "skills", "herramientas"],
    "idiomas": ["idiomas", "lenguas", "languages"],
    "perfil": ["perfil", "resumen", "sobre mi", "acerca de mi", "objetivo", "summary", "profile"],
}


@dataclass
class TextoCV:
    completo: str
    lineas: list[str]
    secciones: dict[str, list[str]] = field(default_factory=dict)


def leer_pdf(contenido: bytes) -> TextoCV:
    lector = PdfReader(BytesIO(contenido))
    texto = "\n".join((pagina.extract_text() or "") for pagina in lector.pages)
    lineas = [re.sub(r"[ \t]+", " ", l).strip() for l in texto.splitlines()]
    return TextoCV(completo=texto, lineas=lineas, secciones=dividir_secciones(lineas))


def _seccion_de(linea: str) -> str | None:
    """Una línea es encabezado si es corta y coincide con alguno de los nombres conocidos."""
    n = normalizar(linea).strip(" :.-•")
    if not n or len(n) > 35:
        return None
    for seccion, nombres in ENCABEZADOS.items():
        if n in nombres:
            return seccion
    return None


def dividir_secciones(lineas: list[str]) -> dict[str, list[str]]:
    secciones: dict[str, list[str]] = {}
    actual = "encabezado"
    for linea in lineas:
        seccion = _seccion_de(linea)
        if seccion:
            actual = seccion
            secciones.setdefault(actual, [])
            continue
        secciones.setdefault(actual, []).append(linea)
    return secciones


# ---------- Habilidades e idiomas ----------

_NIVEL_PALABRAS = [  # orden: frases más específicas primero
    (r"lengua materna|nativo|nativa|bilingue|native", 6),
    (r"intermedio[ -]avanzado|intermedio alto|upper[ -]intermediate", 4),
    (r"avanzado|fluido|fluent|advanced", 5),
    (r"intermedio|intermediate", 3),
    (r"basico|elemental|principiante|basic|beginner", 2),
]
_MCER = {"a1": 1, "a2": 2, "b1": 3, "b2": 4, "c1": 5, "c2": 6}


def nivel_idioma(fragmento: str) -> int | None:
    """Nivel MCER (1..6) a partir del texto que acompaña al idioma."""
    n = normalizar(fragmento)
    m = re.search(r"\b([abc][12])\b", n)
    if m:
        return _MCER[m.group(1)]
    m = re.search(r"toefl[^0-9]{0,12}(\d{3})", n)
    if m:  # TOEFL ITP (310–677)
        p = int(m.group(1))
        return 5 if p >= 627 else 4 if p >= 543 else 3 if p >= 460 else 2 if p >= 337 else 1
    for patron, nivel in _NIVEL_PALABRAS:
        if re.search(rf"\b(?:{patron})\b", n):
            return nivel
    return None


@dataclass
class Hallazgo:
    habilidad_id: str
    nombre: str
    categoria: str
    nivel: int | None
    evidencia: str


def _terminos_catalogo(sesion: Session) -> list[tuple[str, str, str, str]]:
    """(termino_normalizado, habilidad_id, nombre, categoria) de nombres y alias."""
    return [
        tuple(f)
        for f in sesion.execute(
            text(
                """select h.nombre_normalizado, h.id::text, h.nombre, h.categoria::text from catalogo.habilidades h
                   union all
                   select a.alias_normalizado, h.id::text, h.nombre, h.categoria::text
                   from catalogo.habilidad_alias a join catalogo.habilidades h on h.id = a.habilidad_id"""
            )
        ).all()
    ]


def _patron(termino: str) -> re.Pattern:
    # Bordes que respetan símbolos de lenguajes (c, c#, c++, .net)
    return re.compile(rf"(?<![\w#+.]){re.escape(termino)}(?![\w#+])")


def detectar_habilidades(sesion: Session, cv: TextoCV) -> list[Hallazgo]:
    lineas_hab = cv.secciones.get("habilidades", []) + cv.secciones.get("idiomas", [])
    hallados: dict[str, Hallazgo] = {}
    for termino, hid, nombre, categoria in _terminos_catalogo(sesion):
        # Los términos de 1–2 letras (c, go, js, ml) solo cuentan dentro de Habilidades/Idiomas,
        # para no confundirlos con palabras sueltas del resto del CV.
        fuente = lineas_hab if len(termino) <= 2 else cv.lineas
        patron = _patron(termino)
        for linea in fuente:
            if patron.search(normalizar(linea)):
                nivel = nivel_idioma(linea) if categoria == "idioma" else None
                previo = hallados.get(hid)
                if previo is None or (previo.nivel is None and nivel is not None):
                    hallados[hid] = Hallazgo(hid, nombre, categoria, nivel, linea[:200])
                break
    return sorted(hallados.values(), key=lambda h: (h.categoria, h.nombre))


def guardar_habilidades(sesion: Session, perfil_id, hallazgos: list[Hallazgo]) -> None:
    """Reemplaza lo extraído antes; lo capturado a mano (origen 'manual') se respeta."""
    sesion.execute(text("delete from perfil.perfil_habilidades where perfil_id = :p and origen = 'extraido_cv'"), {"p": perfil_id})
    for h in hallazgos:
        sesion.execute(
            text(
                """insert into perfil.perfil_habilidades (perfil_id, habilidad_id, nivel, origen, evidencia)
                   values (:p, :h, :n, 'extraido_cv', :e) on conflict (perfil_id, habilidad_id) do nothing"""
            ),
            {"p": perfil_id, "h": h.habilidad_id, "n": h.nivel, "e": h.evidencia},
        )
