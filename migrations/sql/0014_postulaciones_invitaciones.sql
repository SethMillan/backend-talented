-- Talented · Migración 0014: postulaciones e invitaciones
-- Postulación: el estudiante registra que aplicó a una vacante (la oferta se completa en su enlace).
-- Invitación: una empresa invita a un candidato a postularse; solo si el estudiante dejó visible su correo.
CREATE TYPE vacantes.estado_postulacion AS ENUM ('enviada', 'retirada');

CREATE TABLE vacantes.postulaciones (
    id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    vacante_id      uuid NOT NULL REFERENCES vacantes.vacantes(id) ON DELETE CASCADE,
    estudiante_id   uuid NOT NULL REFERENCES identidad.usuarios(id) ON DELETE CASCADE,
    estado          vacantes.estado_postulacion NOT NULL DEFAULT 'enviada',
    creada_en       timestamptz NOT NULL DEFAULT now(),
    actualizada_en  timestamptz NOT NULL DEFAULT now(),
    UNIQUE (vacante_id, estudiante_id)
);
CREATE INDEX postulaciones_estudiante_idx ON vacantes.postulaciones (estudiante_id, creada_en DESC);

CREATE TABLE vacantes.invitaciones (
    id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    vacante_id      uuid NOT NULL REFERENCES vacantes.vacantes(id) ON DELETE CASCADE,
    estudiante_id   uuid NOT NULL REFERENCES identidad.usuarios(id) ON DELETE CASCADE,
    empresa_id      uuid NOT NULL REFERENCES vacantes.empresas(id) ON DELETE CASCADE,
    enviada_por     uuid REFERENCES identidad.usuarios(id) ON DELETE SET NULL,
    mensaje         text CHECK (char_length(mensaje) <= 1000),
    creada_en       timestamptz NOT NULL DEFAULT now(),
    vista_en        timestamptz,
    UNIQUE (vacante_id, estudiante_id)
);
CREATE INDEX invitaciones_estudiante_idx ON vacantes.invitaciones (estudiante_id, creada_en DESC);
