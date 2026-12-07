"""Validación de videos de cursos: solo YouTube y Vimeo, convertidos a su URL para incrustar.

Se guarda el enlace original; al responder se agrega `embed_url`, que el front usa en un <iframe>.
YouTube se incrusta desde youtube-nocookie.com, que no guarda cookies de seguimiento hasta que se reproduce.
"""
import re
from urllib.parse import parse_qs, urlparse

_ID_YOUTUBE = re.compile(r"^[A-Za-z0-9_-]{11}$")
_ID_VIMEO = re.compile(r"^\d{5,12}$")


def embed_url(url: str | None) -> str | None:
    """URL para incrustar, o None si el enlace no es de YouTube o Vimeo."""
    if not url:
        return None
    try:
        u = urlparse(url.strip())
    except ValueError:
        return None
    if u.scheme != "https":
        return None
    host = (u.hostname or "").lower().removeprefix("www.").removeprefix("m.")
    partes = [p for p in u.path.split("/") if p]
    video_id = None
    if host in ("youtube.com", "youtube-nocookie.com"):
        if partes[:1] == ["watch"]:
            video_id = (parse_qs(u.query).get("v") or [None])[0]
        elif len(partes) >= 2 and partes[0] in ("embed", "shorts", "live"):
            video_id = partes[1]
        if video_id and _ID_YOUTUBE.match(video_id):
            return f"https://www.youtube-nocookie.com/embed/{video_id}"
    elif host == "youtu.be" and partes:
        if _ID_YOUTUBE.match(partes[0]):
            return f"https://www.youtube-nocookie.com/embed/{partes[0]}"
    elif host == "vimeo.com" and partes and _ID_VIMEO.match(partes[0]):
        return f"https://player.vimeo.com/video/{partes[0]}"
    elif host == "player.vimeo.com" and len(partes) >= 2 and partes[0] == "video" and _ID_VIMEO.match(partes[1]):
        return f"https://player.vimeo.com/video/{partes[1]}"
    return None


def validar(url: str | None) -> str | None:
    if url is not None and embed_url(url) is None:
        raise ValueError("El video debe ser un enlace https de YouTube o Vimeo")
    return url
