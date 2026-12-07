"""Genera el PDF del CV adaptado con reportlab (una columna, fácil de leer para personas y para ATS)."""
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import HRFlowable, KeepTogether, Paragraph, SimpleDocTemplate, Spacer

from app.core.config import obtener_configuracion

ACENTO = colors.HexColor("#1F4E79")
GRIS = colors.HexColor("#555555")

E = {
    "nombre": ParagraphStyle("nombre", fontName="Helvetica-Bold", fontSize=20, leading=24, alignment=TA_CENTER, textColor=ACENTO),
    "contacto": ParagraphStyle("contacto", fontName="Helvetica", fontSize=9.5, leading=13, alignment=TA_CENTER, textColor=GRIS),
    "objetivo": ParagraphStyle("objetivo", fontName="Helvetica-Oblique", fontSize=9.5, leading=13, alignment=TA_CENTER, textColor=GRIS),
    "seccion": ParagraphStyle("seccion", fontName="Helvetica-Bold", fontSize=11.5, leading=14, textColor=ACENTO, spaceBefore=10, spaceAfter=2),
    "texto": ParagraphStyle("texto", fontName="Helvetica", fontSize=10, leading=13.5),
    "titulo": ParagraphStyle("titulo", fontName="Helvetica-Bold", fontSize=10.5, leading=13.5, spaceBefore=4),
    "detalle": ParagraphStyle("detalle", fontName="Helvetica", fontSize=9, leading=12, textColor=GRIS),
}


def _t(valor) -> str:
    return escape(str(valor)) if valor not in (None, "") else ""


def _seccion(nombre: str) -> list:
    return [Paragraph(nombre.upper(), E["seccion"]), HRFlowable(width="100%", thickness=0.6, color=ACENTO, spaceAfter=4)]


def _marca_borrador(lienzo, doc):
    lienzo.saveState()
    lienzo.setFont("Helvetica-Bold", 60)
    lienzo.setFillColor(colors.Color(0.85, 0.85, 0.85, alpha=0.5))
    lienzo.translate(letter[0] / 2, letter[1] / 2)
    lienzo.rotate(45)
    lienzo.drawCentredString(0, 0, "BORRADOR")
    lienzo.restoreState()


def generar_pdf(contenido: dict, *, borrador: bool) -> bytes:
    salida = BytesIO()
    doc = SimpleDocTemplate(salida, pagesize=letter, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=1.6 * cm, bottomMargin=1.6 * cm,
                            title=f"CV - {contenido.get('datos', {}).get('nombre') or 'Talented'}", author="Talented")
    d = contenido.get("datos") or {}
    h: list = [Paragraph(_t(d.get("nombre")) or "Curriculum vitae", E["nombre"])]
    contacto = " · ".join(_t(x) for x in (d.get("correo"), d.get("ubicacion")) if x)
    if contacto:
        h.append(Paragraph(contacto, E["contacto"]))
    vac = contenido.get("vacante")
    if vac:
        h.append(Paragraph(f"Postulación: {_t(vac.get('titulo'))}" + (f" · {_t(vac.get('empresa'))}" if vac.get("empresa") else ""), E["objetivo"]))
    h.append(Spacer(1, 6))

    if contenido.get("resumen"):
        h += _seccion("Perfil") + [Paragraph(_t(contenido["resumen"]), E["texto"])]

    if contenido.get("experiencia"):
        h += _seccion("Experiencia")
        for x in contenido["experiencia"]:
            cabeza = " · ".join(filter(None, [_t(x.get("puesto")), _t(x.get("organizacion"))]))
            meta = " · ".join(filter(None, [_t((x.get("tipo") or "").replace("_", " ").capitalize()), _t(x.get("periodo"))]))
            bloque = [Paragraph(cabeza, E["titulo"])]
            if meta:
                bloque.append(Paragraph(meta, E["detalle"]))
            if x.get("descripcion"):
                bloque.append(Paragraph(_t(x["descripcion"]), E["texto"]))
            h.append(KeepTogether(bloque))

    if contenido.get("formacion"):
        h += _seccion("Formación")
        for f in contenido["formacion"]:
            bloque = [Paragraph(_t(f.get("titulo")) or _t(f.get("institucion")), E["titulo"])]
            meta = " · ".join(filter(None, [_t(f.get("institucion")) if f.get("titulo") else "", _t(f.get("periodo"))]))
            if meta:
                bloque.append(Paragraph(meta, E["detalle"]))
            h.append(KeepTogether(bloque))

    def lista(items: list[dict]) -> str:
        partes = []
        for i in items:
            txt = _t(i["nombre"]) + (f" ({_t(i['nivel'])})" if i.get("nivel") else "") + ("*" if i.get("acreditada") else "")
            partes.append(f"<b>{txt}</b>" if i.get("relevante") else txt)
        return " · ".join(partes)

    if contenido.get("habilidades"):
        h += _seccion("Habilidades") + [Paragraph(lista(contenido["habilidades"]), E["texto"])]
    if contenido.get("idiomas"):
        h += _seccion("Idiomas") + [Paragraph(lista(contenido["idiomas"]), E["texto"])]
    if any(i.get("acreditada") for i in (contenido.get("habilidades") or []) + (contenido.get("idiomas") or [])):
        h.append(Paragraph("* Acreditada con una insignia de Talented", E["detalle"]))

    if contenido.get("insignias"):
        h += _seccion("Insignias verificadas")
        base = obtener_configuracion().url_publica_api.rstrip("/")
        for i in contenido["insignias"]:
            linea = f"<b>{_t(i.get('habilidad'))}</b>" + (f" — {_t(i.get('curso'))}" if i.get("curso") else "")
            meta = " · ".join(filter(None, [f"{i['resultado']:g}/100" if i.get("resultado") is not None else "", _t(i.get("fecha"))]))
            h.append(Paragraph(linea + (f" <font color='#555555'>({meta})</font>" if meta else ""), E["texto"]))
            if i.get("codigo_verificacion"):
                url = f"{base}/insignias/verificar/{_t(i['codigo_verificacion'])}"
                h.append(Paragraph(f"Verificar: <link href='{url}' color='#1F4E79'>{url}</link>", E["detalle"]))

    doc.build(h, onFirstPage=_marca_borrador if borrador else (lambda *_: None),
              onLaterPages=_marca_borrador if borrador else (lambda *_: None))
    return salida.getvalue()
