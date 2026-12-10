-- Talented · Migración 0013: seguimiento de candidatos por parte de las empresas
-- Cada empresa marca a los estudiantes que coinciden con sus vacantes como nuevo, guardado o descartado.
-- Sin fila = "nuevo". Es privado de la empresa: el estudiante no lo ve.
CREATE TYPE vacantes.estado_seguimiento AS ENUM ('nuevo', 'guardado', 'descartado');

CREATE TABLE vacantes.seguimiento_candidatos (
    vacante_id      uuid NOT NULL REFERENCES vacantes.vacantes(id) ON DELETE CASCADE,
    estudiante_id   uuid NOT NULL REFERENCES identidad.usuarios(id) ON DELETE CASCADE,
    estado          vacantes.estado_seguimiento NOT NULL DEFAULT 'nuevo',
    actualizado_por uuid REFERENCES identidad.usuarios(id) ON DELETE SET NULL,
    actualizado_en  timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (vacante_id, estudiante_id)
);

CREATE INDEX seguimiento_candidatos_estado_idx ON vacantes.seguimiento_candidatos (vacante_id, estado);
