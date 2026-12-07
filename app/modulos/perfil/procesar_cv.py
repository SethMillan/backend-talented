"""Orquesta el análisis del CV actual y lo registra como tarea en ia.tareas."""
import time

from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core import almacen
from app.core.auditoria import registrar_evento
from app.core.cuenta import Cuenta
from app.modulos.perfil import cv as cv_archivos
from app.modulos.perfil import extraccion
from app.modulos.perfil.servicio import leer_perfil


def procesar(sesion: Session, cuenta: Cuenta) -> dict:
    actual = cv_archivos.obtener(sesion, cuenta)
    pid = sesion.execute(text("select perfil_id from perfil.cv_archivos where id = :id"), {"id": actual["id"]}).scalar_one()

    tarea_id = sesion.execute(
        text(
            """insert into ia.tareas (usuario_id, tipo, estado, referencia_id, intentos, iniciada_en)
               values (:u, 'analisis_cv', 'procesando', :r, 1, now()) returning id"""
        ),
        {"u": cuenta.id, "r": actual["id"]},
    ).scalar_one()
    sesion.commit()

    inicio = time.monotonic()
    try:
        texto = extraccion.leer_pdf(almacen.ruta(actual["storage_key"]).read_bytes())
        if len(texto.completo.strip()) < 30:
            raise ValueError("No se pudo leer texto del PDF; puede ser una imagen escaneada")
        hallazgos = extraccion.detectar_habilidades(sesion, texto)
        extraccion.guardar_habilidades(sesion, pid, hallazgos)
        estudios = extraccion.a_estudios(extraccion.agrupar(texto.secciones.get("estudios", [])))
        experiencias = extraccion.a_experiencias(extraccion.agrupar(texto.secciones.get("experiencia", [])))
        extraccion.guardar_estudios_y_experiencias(sesion, pid, estudios, experiencias)
        resumen = {"habilidades": sum(h.categoria != "idioma" for h in hallazgos),
                   "idiomas": sum(h.categoria == "idioma" for h in hallazgos),
                   "estudios": len(estudios), "experiencias": len(experiencias)}

        sesion.execute(text("update perfil.perfiles set datos_revisados = false, actualizado_en = now() where id = :p"), {"p": pid})
        sesion.execute(
            text("update ia.tareas set estado = 'completada', progreso = 100, terminada_en = now() where id = :t"), {"t": tarea_id}
        )
        sesion.execute(
            text(
                """insert into ia.registros_ia (usuario_id, tarea_id, modelo, version_prompt, duracion_ms)
                   values (:u, :t, 'extractor-reglas', :v, :d)"""
            ),
            {"u": cuenta.id, "t": tarea_id, "v": extraccion.VERSION_EXTRACTOR, "d": int((time.monotonic() - inicio) * 1000)},
        )
        registrar_evento(sesion, actor_id=cuenta.id, actor_rol=cuenta.rol, accion="procesar_cv", entidad="cv_archivo",
                         entidad_id=actual["id"], detalle=resumen)
        sesion.commit()
    except Exception as error:
        sesion.rollback()
        mensaje = str(error) if isinstance(error, ValueError) else "No se pudo procesar el PDF"
        sesion.execute(
            text("update ia.tareas set estado = 'fallida', error = :e, terminada_en = now() where id = :t"),
            {"e": mensaje[:500], "t": tarea_id},
        )
        sesion.commit()
        raise HTTPException(422, mensaje) from error

    return {"tarea_id": str(tarea_id), "extraido": resumen, "perfil": leer_perfil(sesion, cuenta.id)}
