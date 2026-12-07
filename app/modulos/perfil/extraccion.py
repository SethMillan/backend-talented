"""Extracción de datos del CV en PDF con reglas (sin modelo de IA).

Pasos: texto del PDF -> secciones por encabezado -> habilidades e idiomas contra el catálogo
-> estudios y experiencia agrupando títulos, fechas y descripción.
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


# ---------- Estudios y experiencia ----------

_MESES = {
    "ene": 1, "jan": 1, "feb": 2, "mar": 3, "abr": 4, "apr": 4, "may": 5, "jun": 6, "jul": 7,
    "ago": 8, "aug": 8, "sep": 9, "set": 9, "oct": 10, "nov": 11, "dic": 12, "dec": 12,
}
_FECHA = r"(?:(?P<{p}mes>[a-z]{{3}})[a-z]*\.?\s+(?:de\s+)?|(?P<{p}mesnum>\d{{1,2}})\s*/\s*)?(?P<{p}anio>(?:19|20)\d{{2}})"
_ACTUAL = r"actual(?:idad)?|presente|hoy|en curso|present|current|now"
RANGO = re.compile(
    rf"{_FECHA.format(p='i')}(?:\s*(?:-|–|—|a|al|hasta|to)\s*(?:(?P<actual>{_ACTUAL})|{_FECHA.format(p='f')}))?"
)


@dataclass
class Fechas:
    inicio: "date | None" = None
    fin: "date | None" = None
    en_curso: bool = False


def _fecha(m: re.Match, p: str):
    from datetime import date

    anio = int(m.group(f"{p}anio"))
    mes = 1
    if m.group(f"{p}mes"):
        mes = _MESES.get(m.group(f"{p}mes")[:3], 1)
    elif m.group(f"{p}mesnum"):
        mes = min(max(int(m.group(f"{p}mesnum")), 1), 12)
    return date(anio, mes, 1)


def buscar_fechas(linea: str) -> tuple[Fechas | None, str]:
    """Devuelve las fechas encontradas en la línea y el resto del texto sin ellas."""
    n = normalizar(linea)
    m = RANGO.search(n)
    if not m:
        return None, linea
    f = Fechas(inicio=_fecha(m, "i"))
    if m.group("actual"):
        f.en_curso = True
    elif m.group("fanio"):
        f.fin = _fecha(m, "f")
        if f.fin < f.inicio:
            f.fin = None
    # Quita de la línea original las partes que traen el año ("Acme | Ene 2023 - Jun 2023" -> "Acme")
    partes = re.split(r"\s*[|,·]\s*|\s+[–—]\s+|\s{2,}", linea)
    resto = " | ".join(p for p in partes if p and not re.search(r"(19|20)\d{2}", p)).strip(" |-–—()")
    return f, (resto if len(resto) > 3 else "")


def _es_descripcion(linea: str) -> bool:
    return len(linea) > 60 or linea.endswith(".") or linea[:1] in "•-*·▪"


@dataclass
class Bloque:
    titulos: list[str] = field(default_factory=list)
    fechas: Fechas | None = None
    descripcion: list[str] = field(default_factory=list)


def agrupar(lineas: list[str]) -> list[Bloque]:
    """Agrupa las líneas de una sección en entradas: títulos, fechas y descripción."""
    bloques: list[Bloque] = []
    actual = Bloque()
    for linea in (l for l in lineas if l):
        fechas, resto = buscar_fechas(linea)
        if fechas and actual.fechas is None and not actual.descripcion:
            actual.fechas = fechas
            actual.titulos.extend(t for t in resto.split(" | ") if t)
            continue
        if actual.fechas is None and not actual.descripcion and not _es_descripcion(linea):
            actual.titulos.append(linea)
            continue
        if _es_descripcion(linea) and (actual.titulos or actual.fechas):
            actual.descripcion.append(linea.lstrip("•-*·▪ ").strip())
            continue
        # Línea corta después de fechas o descripción: empieza otra entrada
        if actual.titulos or actual.fechas:
            bloques.append(actual)
        actual = Bloque()
        if fechas:
            actual.fechas = fechas
            actual.titulos.extend(t for t in resto.split(" | ") if t)
        else:
            actual.titulos.append(linea)
    if actual.titulos or actual.fechas:
        bloques.append(actual)
    return [b for b in bloques if b.titulos]


_INSTITUCION = re.compile(
    r"\b(instituto|universidad|tecnologico|colegio|escuela|preparatoria|facultad|cbtis|cetis|conalep|cecyt|cobach|bachilleres|university|college|school|academy|academia|platzi|coursera|udemy)\b"
)
_NIVELES = [
    ("doctorado", r"doctorado|phd|doctor"),
    ("maestria", r"maestria|master|mba"),
    ("ingenieria", r"ingenieria|ingeniero|engineering"),
    ("licenciatura", r"licenciatura|licenciado|bachelor"),
    ("tsu", r"tecnico superior|tsu"),
    ("bachillerato", r"bachillerato|preparatoria|prepa|cbtis|cetis|conalep|cecyt|cobach|high school"),
    ("curso", r"curso|certificacion|certificado|diplomado|bootcamp|taller|course|certification"),
]


def a_estudios(bloques: list[Bloque]) -> list[dict]:
    estudios = []
    for b in bloques:
        titulos = [p.strip() for t in b.titulos for p in t.split(",") if p.strip()] if len(b.titulos) == 1 else b.titulos
        b = Bloque(titulos, b.fechas, b.descripcion)
        inst = next((t for t in b.titulos if _INSTITUCION.search(normalizar(t))), b.titulos[0])
        otros = [t for t in b.titulos if t is not inst]
        titulo = " ".join(otros) or None
        base = normalizar(f"{titulo or ''} {inst}")
        nivel = next((n for n, patron in _NIVELES if re.search(rf"\b(?:{patron})", base)), None)
        f = b.fechas or Fechas()
        estudios.append({
            "institucion": inst[:200], "titulo": titulo[:200] if titulo else None, "nivel": nivel,
            "fecha_inicio": f.inicio, "fecha_fin": f.fin, "en_curso": f.en_curso,
        })
    return estudios


_EMPRESA = re.compile(r"\b(s\.?a\.?|de c\.?v\.?|inc|corp|ltd|llc|grupo|software|tecnolog\w*|consultor\w*|labs?|solutions?|soluciones|systems?|sistemas)\b")


def _tipo_experiencia(texto: str) -> str:
    n = normalizar(texto)
    if re.search(r"\bresiden(cia|te)\b", n):
        return "residencia"
    if re.search(r"\b(practicas|practicante|becari[oa]|intern(ship)?|servicio social)\b", n):
        return "practicas"
    if re.search(r"\bvoluntari\w*|volunteer", n):
        return "voluntariado"
    if re.match(r"(proyecto|project)\b", n):
        return "proyecto"
    return "empleo"


def a_experiencias(bloques: list[Bloque]) -> list[dict]:
    experiencias = []
    for b in bloques:
        titulo = b.titulos[0]
        tipo = _tipo_experiencia(" ".join(b.titulos + b.descripcion))
        puesto, organizacion = None, titulo
        limpio = re.sub(r"^(proyecto|project)\s*[:\-–]\s*", "", titulo, flags=re.I)
        partes = [p.strip() for p in re.split(r"\s+[-–—|@]\s+|\s+en\s+|\s+at\s+", limpio, maxsplit=1) if p.strip()]
        if len(partes) == 2:
            a, c = partes
            puesto, organizacion = (c, a) if _EMPRESA.search(normalizar(a)) and not _EMPRESA.search(normalizar(c)) else (a, c)
        else:
            organizacion = limpio
        if len(b.titulos) > 1 and puesto is None:
            puesto = b.titulos[1]
        f = b.fechas or Fechas()
        experiencias.append({
            "organizacion": organizacion[:200], "puesto": puesto[:200] if puesto else None, "tipo": tipo,
            "descripcion": " ".join(b.descripcion)[:2000] or None, "fecha_inicio": f.inicio, "fecha_fin": f.fin,
        })
    return experiencias


def guardar_estudios_y_experiencias(sesion: Session, perfil_id, estudios: list[dict], experiencias: list[dict]) -> None:
    """Reemplaza lo extraído antes. Si el estudiante ya capturó a mano la misma institución u organización, no se duplica."""
    for tabla in ("perfil.estudios", "perfil.experiencias"):
        sesion.execute(text(f"delete from {tabla} where perfil_id = :p and origen = 'extraido_cv'"), {"p": perfil_id})
    manuales_est = {normalizar(x) for x in sesion.execute(
        text("select institucion from perfil.estudios where perfil_id = :p"), {"p": perfil_id}).scalars()}
    manuales_exp = {normalizar(x) for x in sesion.execute(
        text("select organizacion from perfil.experiencias where perfil_id = :p"), {"p": perfil_id}).scalars()}
    for e in estudios:
        if normalizar(e["institucion"]) in manuales_est:
            continue
        sesion.execute(
            text("""insert into perfil.estudios (perfil_id, institucion, titulo, nivel, fecha_inicio, fecha_fin, en_curso, origen)
                    values (:p, :institucion, :titulo, cast(:nivel as perfil.nivel_estudio), :fecha_inicio, :fecha_fin, :en_curso, 'extraido_cv')"""),
            {**e, "p": perfil_id},
        )
    for x in experiencias:
        if normalizar(x["organizacion"]) in manuales_exp:
            continue
        sesion.execute(
            text("""insert into perfil.experiencias (perfil_id, organizacion, puesto, tipo, descripcion, fecha_inicio, fecha_fin, origen)
                    values (:p, :organizacion, :puesto, cast(:tipo as perfil.tipo_experiencia), :descripcion, :fecha_inicio, :fecha_fin, 'extraido_cv')"""),
            {**x, "p": perfil_id},
        )
