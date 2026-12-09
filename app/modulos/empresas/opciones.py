"""Opciones cerradas de sector y tamaño, con su etiqueta para mostrar en el front."""
from typing import Literal

Sector = Literal["tecnologia", "manufactura", "servicios", "comercio", "salud", "educacion",
                 "gobierno", "construccion", "agroindustria", "energia", "finanzas", "otro"]
Tamano = Literal["micro", "pequena", "mediana", "grande"]

SECTORES = {
    "tecnologia": "Tecnología y software", "manufactura": "Manufactura e industria", "servicios": "Servicios profesionales",
    "comercio": "Comercio", "salud": "Salud", "educacion": "Educación", "gobierno": "Gobierno y sector público",
    "construccion": "Construcción", "agroindustria": "Agroindustria", "energia": "Energía", "finanzas": "Finanzas y seguros",
    "otro": "Otro",
}
TAMANOS = {
    "micro": "Micro (1 a 10 empleados)", "pequena": "Pequeña (11 a 50 empleados)",
    "mediana": "Mediana (51 a 250 empleados)", "grande": "Grande (más de 250 empleados)",
}


def etiquetas(datos: dict) -> dict:
    """Agrega sector_texto y tamano_texto a una fila de empresa."""
    return {**datos, "sector_texto": SECTORES.get(datos.get("sector")), "tamano_texto": TAMANOS.get(datos.get("tamano"))}
