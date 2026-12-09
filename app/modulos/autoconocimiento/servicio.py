"""Evaluaciones Big Five del estudiante. Datos sensibles: privados por defecto y solo con consentimiento expreso."""
import json
from datetime import date
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.auditoria import registrar_evento
from app.core.config import obtener_configuracion
from app.core.cuenta import Cuenta
from app.modulos.autoconocimiento import calculo

COLUMNAS = "id, instrumento, apertura, responsabilidad, extraversion, amabilidad, estabilidad_emocional, privada, creado_en"


def _edad(nacimiento: date | None) -> int | None:
    if not nacimiento:
        return None
    hoy = date.today()
    return hoy.year - nacimiento.year - ((hoy.month, hoy.day) < (nacimiento.month, nacimiento.day))


def _consentimiento(sesion: Session, usuario_id: UUID, tipo: str) -> dict | None:
    fila = sesion.execute(
        text("""select version_documento, nombre_tutor, otorgado_en from identidad.consentimientos
                where usuario_id = :u and tipo = cast(:t as identidad.tipo_consentimiento) and revocado_en is null
                order by otorgado_en desc limit 1"""),
        {"u": usuario_id, "t": tipo},
    ).mappings().first()
    return dict(fila) if fila else None


def estado(sesion: Session, cuenta: Cuenta) -> dict:
    nacimiento = sesion.execute(
        text("select fecha_nacimiento from perfil.estudiantes where usuario_id = :u"), {"u": cuenta.id}
    ).scalar_one_or_none()
    edad = _edad(nacimiento)
    menor = edad is not None and edad < 18
    sensibles = _consentimiento(sesion, cuenta.id, "datos_sensibles")
    tutor = _consentimiento(sesion, cuenta.id, "tutor") if menor else None
    faltantes = []
    if edad is None:
        faltantes.append("Captura tu fecha de nacimiento en PATCH /perfil")
    if not sensibles:
        faltantes.append("Acepta el uso de datos sensibles en POST /autoconocimiento/consentimiento")
    if menor and not tutor:
        faltantes.append("Por ser menor de edad, tu madre, padre o tutor debe autorizarlo")
    evaluaciones = sesion.execute(
        text("select count(*) from autoconocimiento.evaluaciones_big_five where usuario_id = :u"), {"u": cuenta.id}
    ).scalar_one()
    return {"puede_evaluar": not faltantes, "pendiente": faltantes, "es_menor": menor,
            "consentimiento_datos_sensibles": sensibles, "consentimiento_tutor": tutor, "evaluaciones": evaluaciones}


def dar_consentimiento(sesion: Session, cuenta: Cuenta) -> dict:
    if not _consentimiento(sesion, cuenta.id, "datos_sensibles"):
        sesion.execute(
            text("insert into identidad.consentimientos (usuario_id, tipo, version_documento) values (:u, 'datos_sensibles', :v)"),
            {"u": cuenta.id, "v": obtener_configuracion().aviso_privacidad_version},
        )
        registrar_evento(sesion, actor_id=cuenta.id, actor_rol=cuenta.rol, accion="consentir_datos_sensibles",
                         entidad="consentimiento", entidad_id=cuenta.id)
        sesion.commit()
    return estado(sesion, cuenta)


def cuestionario_publico() -> dict:
    """Cuestionario sin el rasgo ni si la afirmación está invertida, para no sesgar las respuestas."""
    q = calculo.cuestionario()
    return {k: v for k, v in q.items() if k != "reactivos"} | {
        "reactivos": [{"id": r["id"], "texto": r["texto"]} for r in q["reactivos"]]
    }


def evaluar(sesion: Session, cuenta: Cuenta, respuestas: dict[int, int]) -> dict:
    situacion = estado(sesion, cuenta)
    if not situacion["puede_evaluar"]:
        raise HTTPException(status.HTTP_403_FORBIDDEN, " · ".join(situacion["pendiente"]))
    esperados = {r["id"] for r in calculo.cuestionario()["reactivos"]}
    if set(respuestas) != esperados:
        faltan = sorted(esperados - set(respuestas))
        raise HTTPException(422, f"Faltan respuestas: {faltan}" if faltan else "Hay reactivos que no existen en el cuestionario")
    puntajes = calculo.calificar(respuestas)
    eid = sesion.execute(
        text(f"""insert into autoconocimiento.evaluaciones_big_five
                 (usuario_id, instrumento, respuestas, apertura, responsabilidad, extraversion, amabilidad, estabilidad_emocional)
                 values (:u, :i, cast(:r as jsonb), :ap, :re, :ex, :am, :es) returning id"""),
        {"u": cuenta.id, "i": calculo.cuestionario()["instrumento"], "r": json.dumps({str(k): v for k, v in sorted(respuestas.items())}),
         "ap": puntajes["apertura"], "re": puntajes["responsabilidad"], "ex": puntajes["extraversion"],
         "am": puntajes["amabilidad"], "es": puntajes["estabilidad_emocional"]},
    ).scalar_one()
    # En la bitácora no se guardan respuestas ni puntajes: son datos sensibles
    registrar_evento(sesion, actor_id=cuenta.id, actor_rol=cuenta.rol, accion="evaluacion_big_five", entidad="evaluacion_big_five", entidad_id=eid)
    sesion.commit()
    return detalle(sesion, cuenta, eid)


def _formato(fila: dict, respuestas: dict | None = None) -> dict:
    d = dict(fila)
    puntajes = {r: float(d.pop(r)) for r in calculo.RASGOS}
    d["resultados"] = calculo.resultados(puntajes)
    if respuestas is not None:
        d["consistencia"] = calculo.consistencia({int(k): v for k, v in respuestas.items()})
    d["aviso"] = "Resultado orientativo para conocerte mejor; no es un diagnóstico psicológico ni se usa para calcular coincidencias con vacantes."
    return d


def listar(sesion: Session, cuenta: Cuenta) -> list[dict]:
    filas = sesion.execute(
        text(f"select {COLUMNAS} from autoconocimiento.evaluaciones_big_five where usuario_id = :u order by creado_en desc"),
        {"u": cuenta.id},
    ).mappings().all()
    return [_formato(f) for f in filas]


def detalle(sesion: Session, cuenta: Cuenta, evaluacion_id: UUID) -> dict:
    fila = sesion.execute(
        text(f"select {COLUMNAS}, respuestas from autoconocimiento.evaluaciones_big_five where id = :id and usuario_id = :u"),
        {"id": evaluacion_id, "u": cuenta.id},
    ).mappings().first()
    if fila is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No existe esa evaluación en tu cuenta")
    datos = dict(fila)
    return _formato({k: v for k, v in datos.items() if k != "respuestas"}, datos["respuestas"])


def borrar(sesion: Session, cuenta: Cuenta, evaluacion_id: UUID) -> None:
    fila = sesion.execute(
        text("delete from autoconocimiento.evaluaciones_big_five where id = :id and usuario_id = :u returning id"),
        {"id": evaluacion_id, "u": cuenta.id},
    ).first()
    if fila is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No existe esa evaluación en tu cuenta")
    registrar_evento(sesion, actor_id=cuenta.id, actor_rol=cuenta.rol, accion="borrar_evaluacion_big_five",
                     entidad="evaluacion_big_five", entidad_id=evaluacion_id)
    sesion.commit()


# ----- Menores de edad y control del estudiante sobre sus datos -----
def consentimiento_tutor(sesion: Session, cuenta: Cuenta, nombre_tutor: str, parentesco: str) -> dict:
    situacion = estado(sesion, cuenta)
    if not situacion["es_menor"]:
        raise HTTPException(422, "Solo hace falta para menores de 18 años")
    if situacion["consentimiento_tutor"]:
        raise HTTPException(status.HTTP_409_CONFLICT, "Ya hay un consentimiento de tutor vigente")
    sesion.execute(
        text("""insert into identidad.consentimientos (usuario_id, tipo, version_documento, nombre_tutor)
                values (:u, 'tutor', :v, :n)"""),
        {"u": cuenta.id, "v": obtener_configuracion().aviso_privacidad_version, "n": f"{nombre_tutor.strip()} ({parentesco})"},
    )
    registrar_evento(sesion, actor_id=cuenta.id, actor_rol=cuenta.rol, accion="consentimiento_tutor", entidad="consentimiento",
                     entidad_id=cuenta.id, detalle={"parentesco": parentesco})
    sesion.commit()
    return estado(sesion, cuenta)


def revocar(sesion: Session, cuenta: Cuenta) -> dict:
    """Revoca el consentimiento de datos sensibles y borra todas las evaluaciones (derecho de cancelación)."""
    if not _consentimiento(sesion, cuenta.id, "datos_sensibles"):
        raise HTTPException(status.HTTP_409_CONFLICT, "No hay un consentimiento vigente que revocar")
    sesion.execute(
        text("""update identidad.consentimientos set revocado_en = now()
                where usuario_id = :u and tipo in ('datos_sensibles', 'tutor') and revocado_en is null"""),
        {"u": cuenta.id},
    )
    borradas = sesion.execute(
        text("delete from autoconocimiento.evaluaciones_big_five where usuario_id = :u"), {"u": cuenta.id}
    ).rowcount
    registrar_evento(sesion, actor_id=cuenta.id, actor_rol=cuenta.rol, accion="revocar_datos_sensibles", entidad="consentimiento",
                     entidad_id=cuenta.id, detalle={"evaluaciones_borradas": borradas})
    sesion.commit()
    return {**estado(sesion, cuenta), "evaluaciones_borradas": borradas}


def compartir(sesion: Session, cuenta: Cuenta, evaluacion_id: UUID, compartir_resumen: bool) -> dict:
    """Solo una evaluación puede estar compartida: al compartir una, las demás vuelven a ser privadas."""
    detalle(sesion, cuenta, evaluacion_id)
    if compartir_resumen:
        sesion.execute(text("update autoconocimiento.evaluaciones_big_five set privada = true where usuario_id = :u"), {"u": cuenta.id})
    sesion.execute(
        text("update autoconocimiento.evaluaciones_big_five set privada = :p where id = :id"),
        {"p": not compartir_resumen, "id": evaluacion_id},
    )
    registrar_evento(sesion, actor_id=cuenta.id, actor_rol=cuenta.rol, accion="compartir_big_five" if compartir_resumen else "ocultar_big_five",
                     entidad="evaluacion_big_five", entidad_id=evaluacion_id)
    sesion.commit()
    return detalle(sesion, cuenta, evaluacion_id)


def resumen_compartido(sesion: Session, usuario_id: UUID) -> list[dict] | None:
    """Solo rasgo y nivel (sin puntajes ni respuestas) de la evaluación que el estudiante decidió compartir."""
    fila = sesion.execute(
        text(f"""select {COLUMNAS} from autoconocimiento.evaluaciones_big_five
                 where usuario_id = :u and not privada order by creado_en desc limit 1"""),
        {"u": usuario_id},
    ).mappings().first()
    if fila is None:
        return None
    return [{"rasgo": r["nombre"], "nivel": r["nivel"]} for r in _formato(fila)["resultados"]]
