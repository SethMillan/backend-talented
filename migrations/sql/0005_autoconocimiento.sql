-- Talented · Migración 0005: evaluación Big Five (RF-30 a RF-34). Datos sensibles: privados por defecto.

CREATE SCHEMA IF NOT EXISTS autoconocimiento;

CREATE TABLE autoconocimiento.evaluaciones_big_five (
  id                     uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  usuario_id             uuid NOT NULL REFERENCES identidad.usuarios (id) ON DELETE CASCADE,
  instrumento            text NOT NULL DEFAULT 'IPIP-50',
  respuestas             jsonb NOT NULL,
  apertura               numeric(5,2) NOT NULL CHECK (apertura BETWEEN 0 AND 100),
  responsabilidad        numeric(5,2) NOT NULL CHECK (responsabilidad BETWEEN 0 AND 100),
  extraversion           numeric(5,2) NOT NULL CHECK (extraversion BETWEEN 0 AND 100),
  amabilidad             numeric(5,2) NOT NULL CHECK (amabilidad BETWEEN 0 AND 100),
  estabilidad_emocional  numeric(5,2) NOT NULL CHECK (estabilidad_emocional BETWEEN 0 AND 100),
  privada                boolean NOT NULL DEFAULT true,
  creado_en              timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX evaluaciones_big_five_usuario_idx ON autoconocimiento.evaluaciones_big_five (usuario_id, creado_en DESC);
