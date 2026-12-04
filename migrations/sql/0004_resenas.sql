-- Talented · Migración 0004: reseñas de empresas, reportes y moderación (RF-25 a RF-28)

CREATE SCHEMA IF NOT EXISTS reputacion;

CREATE TYPE reputacion.estado_resena AS ENUM ('publicada', 'oculta', 'eliminada');
CREATE TABLE reputacion.resenas (
  id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  empresa_id      uuid NOT NULL REFERENCES vacantes.empresas (id) ON DELETE CASCADE,
  autor_id        uuid NOT NULL REFERENCES identidad.usuarios (id) ON DELETE CASCADE,
  clima_laboral   smallint NOT NULL CHECK (clima_laboral BETWEEN 1 AND 5),
  estabilidad     smallint NOT NULL CHECK (estabilidad BETWEEN 1 AND 5),
  crecimiento     smallint NOT NULL CHECK (crecimiento BETWEEN 1 AND 5),
  trato_proceso   smallint NOT NULL CHECK (trato_proceso BETWEEN 1 AND 5),
  comentario      text CHECK (char_length(comentario) <= 2000),
  verificada      boolean NOT NULL DEFAULT false,  -- en el MVP no se verifica el proceso (RF-25)
  estado          reputacion.estado_resena NOT NULL DEFAULT 'publicada',
  creado_en       timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT una_resena_por_empresa UNIQUE (empresa_id, autor_id)
);
CREATE INDEX resenas_empresa_idx ON reputacion.resenas (empresa_id) WHERE estado = 'publicada';

CREATE TYPE reputacion.estado_reporte AS ENUM ('abierto', 'aclaracion_solicitada', 'mantenida', 'eliminada');
CREATE TABLE reputacion.reportes_resena (
  id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  resena_id       uuid NOT NULL REFERENCES reputacion.resenas (id) ON DELETE CASCADE,
  reportado_por   uuid REFERENCES identidad.usuarios (id) ON DELETE SET NULL,
  motivo          text NOT NULL,
  estado          reputacion.estado_reporte NOT NULL DEFAULT 'abierto',
  resuelto_por    uuid REFERENCES identidad.usuarios (id) ON DELETE SET NULL,
  resolucion      text,
  creado_en       timestamptz NOT NULL DEFAULT now(),
  resuelto_en     timestamptz
);
CREATE INDEX reportes_resena_pendientes_idx ON reputacion.reportes_resena (estado, creado_en)
  WHERE estado IN ('abierto', 'aclaracion_solicitada');
