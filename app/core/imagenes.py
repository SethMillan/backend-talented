"""Procesamiento seguro de imágenes subidas por usuarios.

La imagen nunca se guarda tal como llega: se abre, se valida, se reduce y se vuelve a codificar.
Así se eliminan los metadatos (EXIF con GPS, cámara, etc.) y cualquier contenido extra escondido
en el archivo (por ejemplo, un archivo que también es HTML o script).
"""
from io import BytesIO

from fastapi import HTTPException
from PIL import Image, ImageOps, UnidentifiedImageError

FORMATOS = {"PNG", "JPEG", "WEBP"}
MAX_LADO_ORIGINAL = 5000  # px; evita "bombas" de descompresión


def preparar_logo(contenido: bytes, *, lado: int = 256) -> bytes:
    try:
        imagen = Image.open(BytesIO(contenido))
        formato = imagen.format
        ancho, alto = imagen.size  # solo lee el encabezado, todavía no descomprime
    except (UnidentifiedImageError, OSError):
        raise HTTPException(415, "El archivo no es una imagen válida")
    if formato not in FORMATOS:
        raise HTTPException(415, "Solo se aceptan imágenes PNG, JPG o WebP")
    if ancho > MAX_LADO_ORIGINAL or alto > MAX_LADO_ORIGINAL:
        raise HTTPException(422, f"La imagen es demasiado grande (máximo {MAX_LADO_ORIGINAL}×{MAX_LADO_ORIGINAL} px)")
    try:
        imagen = ImageOps.exif_transpose(imagen)  # respeta la orientación de fotos de celular
        imagen = imagen.convert("RGBA")
        imagen.thumbnail((lado, lado), Image.Resampling.LANCZOS)
        # Lienzo cuadrado transparente con el logo centrado, para que todos se vean iguales en el front
        lienzo = Image.new("RGBA", (lado, lado), (0, 0, 0, 0))
        lienzo.paste(imagen, ((lado - imagen.width) // 2, (lado - imagen.height) // 2), imagen)
        salida = BytesIO()
        lienzo.save(salida, format="WEBP", quality=85, method=6)  # sin exif ni metadatos
    except (OSError, ValueError):
        raise HTTPException(422,
                            "No se pudo procesar la imagen")
    return salida.getvalue()
