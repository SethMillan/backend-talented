-- Talented · Migración 0003: insignias de cursos (emitidas por el servicio externo de IA) y CV adaptados

CREATE SCHEMA IF NOT EXISTS aprendizaje;
CREATE SCHEMA IF NOT EXISTS cv;

-- Cursos generados por el servicio externo; Talented solo guarda su referencia
CREATE TYPE aprendizaje.estado_curso AS ENUM ('activo', 'retirado');
CREATE TABLE aprendizaje.cursos (
  id                   uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  id_externo           text NOT NULL UNIQUE,
  titulo               text NOT NULL,
  descripcion          text,
  habilidad_id         uuid NOT NULL REFERENCES catalogo.habilidades (id),
  generado_por_ia      boolean NOT NULL DEFAULT true,
  calificacion_minima  numeric(5,2) NOT NULL DEFAULT 80 CHECK (calificacion_minima BETWEEN 0 AND 100),
  estado               aprendizaje.estado_curso NOT NULL DEFAULT 'activo',
  creado_en            timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX cursos_habilidad_idx ON aprendizaje.cursos (habilidad_id);

-- Insignia de dominio: una por curso aprobado (RF-21, RF-22, RN-03)
CREATE TABLE aprendizaje.insignias (
  id                   uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  usuario_id           uuid NOT NULL REFERENCES identidad.usuarios (id) ON DELETE CASCADE,
  curso_id             uuid REFERENCES aprendizaje.cursos (id) ON DELETE SET NULL,
  habilidad_id         uuid NOT NULL REFERENCES catalogo.habilidades (id),
  resultado            numeric(5,2) NOT NULL CHECK (resultado BETWEEN 0 AND 100),
  contenido_cubierto   text,
  codigo_verificacion  text NOT NULL UNIQUE DEFAULT substr(replace(gen_random_uuid()::text, '-', ''), 1, 16),
  publica              boolean NOT NULL DEFAULT false,
  emitida_en           timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT insignia_unica_por_curso UNIQUE (usuario_id, curso_id)
);
CREATE INDEX insignias_usuario_idx ON aprendizaje.insignias (usuario_id, emitida_en DESC);

-- CV adaptado a una vacante (RF-35 a RF-37)
CREATE TYPE cv.formato_cv_generado AS ENUM ('pdf', 'docx');
CREATE TYPE cv.estado_cv_generado AS ENUM ('borrador', 'aprobado', 'retirado');
CREATE TABLE cv.cv_generados (
  id             uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  perfil_id      uuid NOT NULL REFERENCES perfil.perfiles (id) ON DELETE CASCADE,
  vacante_id     uuid REFERENCES vacantes.vacantes (id) ON DELETE SET NULL,
  version        integer NOT NULL DEFAULT 1,
  formato        cv.formato_cv_generado NOT NULL DEFAULT 'pdf',
  contenido      jsonb NOT NULL,
  storage_key    text,
  estado         cv.estado_cv_generado NOT NULL DEFAULT 'borrador',
  creado_en      timestamptz NOT NULL DEFAULT now(),
  aprobado_en    timestamptz
);
CREATE INDEX cv_generados_perfil_idx ON cv.cv_generados (perfil_id, creado_en DESC);
