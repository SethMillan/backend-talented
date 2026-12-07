"""Cálculo de coincidencia entre un perfil y una vacante (funciones puras, sin base de datos).

Versión 'reglas-v1' — explicable para el estudiante:
  * Cada habilidad requerida pesa `peso` (1–5); si es obligatoria pesa 1.5 veces más.
  * Crédito por habilidad: 1 si la tiene con el nivel pedido (o no se pidió nivel),
    nivel_actual / nivel_minimo si tiene menos, 0.7 si la tiene sin nivel registrado, 0 si no la tiene.
  * Porcentaje = 85 % habilidades + 15 % carrera (si la vacante no pide carrera, ese 15 % se da completo).
  * Si la vacante no lista habilidades no hay forma de medir: se reporta 50 % (o 20 % si la carrera no coincide).
"""
from dataclasses import dataclass, field

from app.core.texto import normalizar

VERSION = "reglas-v1"
PESO_HABILIDADES = 0.85
CREDITO_SIN_NIVEL = 0.7
FACTOR_OBLIGATORIA = 1.5


@dataclass(frozen=True)
class Requisito:
    habilidad_id: str
    nombre: str
    categoria: str
    obligatoria: bool
    nivel_minimo: int | None
    peso: int


@dataclass
class Brecha:
    habilidad_id: str
    nombre: str
    categoria: str
    tipo: str  # falta | nivel_insuficiente | nivel_sin_confirmar
    obligatoria: bool
    nivel_actual: int | None
    nivel_requerido: int | None


@dataclass
class Resultado:
    porcentaje: float
    cumplidas: list[str] = field(default_factory=list)
    brechas: list[Brecha] = field(default_factory=list)
    carrera_coincide: bool = True
    explicacion: str = ""


def carrera_coincide(carrera_estudiante: str | None, carreras_vacante: list[str]) -> bool:
    if not carreras_vacante:
        return True
    if not carrera_estudiante:
        return False
    propia = normalizar(carrera_estudiante)
    return any(normalizar(c) in propia or propia in normalizar(c) for c in carreras_vacante if c.strip())


def calcular(habilidades: dict[str, int | None], carrera: str | None, requisitos: list[Requisito],
             carreras_vacante: list[str]) -> Resultado:
    """`habilidades` es {habilidad_id: nivel o None} del estudiante."""
    coincide = carrera_coincide(carrera, carreras_vacante)
    if not requisitos:
        return Resultado(
            porcentaje=50.0 if coincide else 20.0,
            carrera_coincide=coincide,
            explicacion="La vacante no lista habilidades, así que el porcentaje es solo orientativo.",
        )

    total = obtenido = 0.0
    r = Resultado(porcentaje=0, carrera_coincide=coincide)
    for q in requisitos:
        peso = q.peso * (FACTOR_OBLIGATORIA if q.obligatoria else 1)
        total += peso
        if q.habilidad_id not in habilidades:
            r.brechas.append(Brecha(q.habilidad_id, q.nombre, q.categoria, "falta", q.obligatoria, None, q.nivel_minimo))
            continue
        nivel = habilidades[q.habilidad_id]
        if q.nivel_minimo is None or (nivel is not None and nivel >= q.nivel_minimo):
            credito = 1.0
            r.cumplidas.append(q.nombre)
        elif nivel is None:
            credito = CREDITO_SIN_NIVEL
            r.brechas.append(Brecha(q.habilidad_id, q.nombre, q.categoria, "nivel_sin_confirmar", q.obligatoria, None, q.nivel_minimo))
        else:
            credito = nivel / q.nivel_minimo
            r.brechas.append(Brecha(q.habilidad_id, q.nombre, q.categoria, "nivel_insuficiente", q.obligatoria, nivel, q.nivel_minimo))
        obtenido += peso * credito

    r.porcentaje = round(100 * (PESO_HABILIDADES * obtenido / total + (1 - PESO_HABILIDADES) * (1 if coincide else 0)), 2)
    faltan_oblig = sum(1 for b in r.brechas if b.obligatoria)
    partes = [f"Cumples {len(r.cumplidas)} de {len(requisitos)} habilidades."]
    if faltan_oblig:
        partes.append(f"Te faltan o no alcanzas el nivel en {faltan_oblig} obligatoria(s).")
    if not coincide:
        partes.append("Tu carrera no está entre las que pide la vacante.")
    r.explicacion = " ".join(partes)
    return r
