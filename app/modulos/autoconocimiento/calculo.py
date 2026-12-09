"""Calificación del IPIP-50 (funciones puras, sin base de datos).

Cada rasgo tiene 10 reactivos de 1 a 5. Los invertidos se califican como 6 − respuesta.
La suma (10 a 50) se lleva a 0–100: (suma − 10) / 40 × 100.
Es el porcentaje de la escala, NO un percentil: no hay normas de población mexicana.
"""
import json
from functools import lru_cache
from pathlib import Path
from statistics import pstdev

RASGOS = ("apertura", "responsabilidad", "extraversion", "amabilidad", "estabilidad_emocional")
NOMBRES = {"apertura": "Apertura", "responsabilidad": "Responsabilidad", "extraversion": "Extraversión",
           "amabilidad": "Amabilidad", "estabilidad_emocional": "Estabilidad emocional"}
CORTE_BAJO, CORTE_ALTO = 40, 60  # cortes fijos de la escala para bajo / medio / alto

INTERPRETACIONES = {
    "apertura": {
        "alto": "Te atraen las ideas nuevas, aprender cosas distintas y resolver problemas de forma creativa. Suelen irte bien proyectos de innovación, investigación o diseño.",
        "medio": "Combinas el gusto por probar cosas nuevas con preferir métodos que ya funcionan. Te adaptas a equipos creativos y a otros más estructurados.",
        "bajo": "Prefieres lo práctico y lo probado. Puedes destacar en roles con procesos claros, operación y mejora continua de lo que ya existe.",
    },
    "responsabilidad": {
        "alto": "Sueles ser organizado, planear y cumplir plazos. Te pueden ir bien roles con objetivos claros, control de calidad o gestión de proyectos.",
        "medio": "Eres organizado cuando hace falta y también flexible. Te ayuda apoyarte en listas o recordatorios cuando hay muchos pendientes.",
        "bajo": "Eres espontáneo y flexible, aunque los plazos y el orden pueden costarte más. Herramientas como agendas o tableros de tareas te ayudarán en la residencia.",
    },
    "extraversion": {
        "alto": "Te energiza convivir y trabajar con otras personas. Pueden irte bien roles de atención a clientes, ventas, liderazgo de equipos o presentaciones.",
        "medio": "Te sientes cómodo tanto en equipo como trabajando solo. Puedes moverte entre tareas de colaboración y de concentración.",
        "bajo": "Prefieres ambientes tranquilos y trabajar con concentración. Puedes destacar en análisis, desarrollo o investigación; en entrevistas, prepararte de antemano te ayudará.",
    },
    "amabilidad": {
        "alto": "Eres cooperativo y empático; la gente se siente a gusto contigo. Aportas mucho a equipos, servicio y roles de apoyo.",
        "medio": "Sabes colaborar y también defender tu punto de vista cuando hace falta.",
        "bajo": "Eres directo y competitivo, cualidades útiles para negociar o tomar decisiones difíciles. Cuidar el tono al dar opiniones te ayudará en equipos.",
    },
    "estabilidad_emocional": {
        "alto": "Mantienes la calma bajo presión y te recuperas rápido de los contratiempos. Te pueden ir bien ambientes dinámicos o con fechas de entrega exigentes.",
        "medio": "Manejas bien el estrés en general, aunque las situaciones muy demandantes pueden afectarte.",
        "bajo": "Eres sensible al estrés y a los cambios. Ambientes de trabajo estables y estrategias para manejar la presión pueden ayudarte; si te afecta mucho, buscar apoyo es una buena decisión.",
    },
}


@lru_cache
def cuestionario() -> dict:
    return json.loads((Path(__file__).parent / "ipip50_es.json").read_text(encoding="utf-8"))


def nivel(puntaje: float) -> str:
    return "bajo" if puntaje < CORTE_BAJO else "alto" if puntaje >= CORTE_ALTO else "medio"


def calificar(respuestas: dict[int, int]) -> dict[str, float]:
    """`respuestas` es {id_reactivo: 1..5} con los 50 reactivos."""
    sumas = {r: 0 for r in RASGOS}
    for reactivo in cuestionario()["reactivos"]:
        valor = respuestas[reactivo["id"]]
        sumas[reactivo["rasgo"]] += 6 - valor if reactivo["invertida"] else valor
    return {r: round((s - 10) / 40 * 100, 2) for r, s in sumas.items()}


def consistencia(respuestas: dict[int, int]) -> dict:
    """Detecta respuestas poco cuidadosas: casi todas iguales, o contradicciones entre reactivos opuestos."""
    valores = list(respuestas.values())
    mas_repetida = max(valores.count(v) for v in set(valores))
    avisos = []
    if mas_repetida >= 40:
        avisos.append("Contestaste casi todo con la misma opción.")
    if pstdev(valores) < 0.5:
        avisos.append("Tus respuestas varían muy poco.")
    # En cada rasgo, contestar 5 a afirmaciones directas e invertidas a la vez es contradictorio
    contradicciones = 0
    for rasgo in RASGOS:
        reactivos = [r for r in cuestionario()["reactivos"] if r["rasgo"] == rasgo]
        directas = [respuestas[r["id"]] for r in reactivos if not r["invertida"]]
        invertidas = [respuestas[r["id"]] for r in reactivos if r["invertida"]]
        if directas and invertidas and sum(directas) / len(directas) >= 4.5 and sum(invertidas) / len(invertidas) >= 4.5:
            contradicciones += 1
    if contradicciones >= 2:
        avisos.append("Hay respuestas contradictorias (estuviste muy de acuerdo con afirmaciones opuestas).")
    return {"confiable": not avisos, "avisos": avisos}


def resultados(puntajes: dict[str, float]) -> list[dict]:
    return [
        {"rasgo": r, "nombre": NOMBRES[r], "puntaje": float(puntajes[r]), "nivel": nivel(float(puntajes[r])),
         "interpretacion": INTERPRETACIONES[r][nivel(float(puntajes[r]))]}
        for r in RASGOS
    ]
