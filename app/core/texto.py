"""Utilidades de texto compartidas."""
import re
import unicodedata


def normalizar(texto: str) -> str:
    """Minúsculas, sin acentos y con espacios simples: 'Inglés  Técnico' -> 'ingles tecnico'.

    Conserva símbolos como '#', '+' y '.' para no confundir C, C# y C++.
    """
    sin_acentos = "".join(c for c in unicodedata.normalize("NFKD", texto) if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", sin_acentos).strip().lower()
