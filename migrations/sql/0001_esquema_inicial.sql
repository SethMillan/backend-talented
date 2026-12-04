-- Talented · Migración 0001: esquema inicial del MVP
-- Fuente: Eraser "Talented · Esquema de base de datos (MVP)" (HU-04)
-- Es el mismo esquema aplicado en Neon el 16 de noviembre de 2026.

-- ===== Extensiones =====
-- gen_random_uuid() viene integrado en Postgres 13+
CREATE EXTENSION IF NOT EXISTS citext;     -- correos sin distinguir mayúsculas
CREATE EXTENSION IF NOT EXISTS vector;     -- pgvector

-- ===== Esquemas (uno por módulo) =====
CREATE SCHEMA IF NOT EXISTS identidad;
CREATE SCHEMA IF NOT EXISTS perfil;
CREATE SCHEMA IF NOT EXISTS catalogo;
CREATE SCHEMA IF NOT EXISTS vacantes;
CREATE SCHEMA IF NOT EXISTS matching;
CREATE SCHEMA IF NOT EXISTS ia;
CREATE SCHEMA IF NOT EXISTS auditoria;

-- ===== Tipos enum =====
CREATE TYPE identidad.rol_usuario          AS ENUM ('estudiante', 'reclutador', 'administrador');
CREATE TYPE identidad.estado_usuario       AS ENUM ('activo', 'suspendido', 'pendiente_borrado');
CREATE TYPE identidad.tipo_consentimiento  AS ENUM ('aviso_privacidad', 'datos_sensibles', 'tutor');
CREATE TYPE perfil.formato_cv              AS ENUM ('pdf', 'docx');
CREATE TYPE perfil.nivel_estudio           AS ENUM ('bachillerato', 'tsu', 'licenciatura', 'ingenieria', 'maestria', 'doctorado', 'curso');
CREATE TYPE perfil.tipo_experiencia        AS ENUM ('empleo', 'residencia', 'practicas', 'proyecto', 'voluntariado');
CREATE TYPE perfil.origen_dato             AS ENUM ('extraido_cv', 'manual');
CREATE TYPE perfil.tipo_nota               AS ENUM ('proyecto', 'habilidad', 'interes');
CREATE TYPE perfil.origen_habilidad        AS ENUM ('extraido_cv', 'nota', 'manual', 'insignia');
CREATE TYPE catalogo.categoria_habilidad   AS ENUM ('tecnica', 'blanda', 'herramienta', 'idioma');
CREATE TYPE vacantes.tipo_fuente           AS ENUM ('directa', 'api', 'enlace', 'convenio', 'prueba');
CREATE TYPE vacantes.modalidad             AS ENUM ('presencial', 'remoto', 'hibrido');
CREATE TYPE vacantes.tipo_vacante          AS ENUM ('residencia', 'practicas', 'primer_empleo');
CREATE TYPE vacantes.estado_vacante        AS ENUM ('vigente', 'vencida', 'retirada');
CREATE TYPE matching.estado_gap            AS ENUM ('abierto', 'cerrado', 'disputado');
CREATE TYPE ia.tipo_tarea                  AS ENUM ('analisis_cv', 'embedding_perfil', 'embedding_vacante', 'matching');
CREATE TYPE ia.estado_tarea                AS ENUM ('en_cola', 'procesando', 'completada', 'fallida');

-- ===== identidad =====
CREATE TABLE identidad.usuarios (
  id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  auth_user_id    uuid NOT NULL UNIQUE,
  correo          citext NOT NULL UNIQUE,
  rol             identidad.rol_usuario NOT NULL DEFAULT 'estudiante',
  estado          identidad.estado_usuario NOT NULL DEFAULT 'activo',
  creado_en       timestamptz NOT NULL DEFAULT now(),
  actualizado_en  timestamptz NOT NULL DEFAULT now(),
  eliminado_en    timestamptz
);
CREATE INDEX usuarios_pendientes_borrado_idx ON identidad.usuarios (estado) WHERE eliminado_en IS NOT NULL;

CREATE TABLE identidad.consentimientos (
  id                 uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  usuario_id         uuid NOT NULL REFERENCES identidad.usuarios (id) ON DELETE CASCADE,
  tipo               identidad.tipo_consentimiento NOT NULL,
  version_documento  text NOT NULL,
  nombre_tutor       text,
  otorgado_en        timestamptz NOT NULL DEFAULT now(),
  revocado_en        timestamptz,
  CONSTRAINT consentimiento_tutor_con_nombre CHECK (tipo <> 'tutor' OR nombre_tutor IS NOT NULL)
);
CREATE INDEX consentimientos_usuario_tipo_idx ON identidad.consentimientos (usuario_id, tipo);

-- ===== perfil =====
CREATE TABLE perfil.estudiantes (
  usuario_id        uuid PRIMARY KEY REFERENCES identidad.usuarios (id) ON DELETE CASCADE,
  fecha_nacimiento  date,
  institucion       text,
  carrera           text,
  semestre          smallint CHECK (semestre BETWEEN 1 AND 20),
  es_egresado       boolean NOT NULL DEFAULT false,
  creado_en         timestamptz NOT NULL DEFAULT now(),
  actualizado_en    timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE perfil.perfiles (
  id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  estudiante_id       uuid NOT NULL UNIQUE REFERENCES perfil.estudiantes (usuario_id) ON DELETE CASCADE,
  resumen             text,
  secciones_visibles  jsonb NOT NULL DEFAULT '{}'::jsonb,
  datos_revisados     boolean NOT NULL DEFAULT false,
  embedding           vector(1536),
  creado_en           timestamptz NOT NULL DEFAULT now(),
  actualizado_en      timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE perfil.cv_archivos (
  id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  perfil_id        uuid NOT NULL REFERENCES perfil.perfiles (id) ON DELETE CASCADE,
  storage_key      text NOT NULL UNIQUE,
  nombre_original  text NOT NULL,
  formato          perfil.formato_cv NOT NULL,
  tamano_bytes     integer NOT NULL CHECK (tamano_bytes > 0 AND tamano_bytes <= 5242880),
  hash_sha256      text NOT NULL,
  es_actual        boolean NOT NULL DEFAULT true,
  subido_en        timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX cv_archivos_perfil_idx ON perfil.cv_archivos (perfil_id);
CREATE UNIQUE INDEX cv_archivos_actual_unico_idx ON perfil.cv_archivos (perfil_id) WHERE es_actual;

CREATE TABLE perfil.estudios (
  id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  perfil_id     uuid NOT NULL REFERENCES perfil.perfiles (id) ON DELETE CASCADE,
  institucion   text NOT NULL,
  titulo        text,
  nivel         perfil.nivel_estudio,
  fecha_inicio  date,
  fecha_fin     date,
  en_curso      boolean NOT NULL DEFAULT false,
  origen        perfil.origen_dato NOT NULL DEFAULT 'manual'
);
CREATE INDEX estudios_perfil_idx ON perfil.estudios (perfil_id);

CREATE TABLE perfil.experiencias (
  id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  perfil_id     uuid NOT NULL REFERENCES perfil.perfiles (id) ON DELETE CASCADE,
  organizacion  text NOT NULL,
  puesto        text,
  tipo          perfil.tipo_experiencia NOT NULL,
  descripcion   text,
  fecha_inicio  date,
  fecha_fin     date,
  origen        perfil.origen_dato NOT NULL DEFAULT 'manual'
);
CREATE INDEX experiencias_perfil_idx ON perfil.experiencias (perfil_id);

CREATE TABLE perfil.notas_libres (
  id         uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  perfil_id  uuid NOT NULL REFERENCES perfil.perfiles (id) ON DELETE CASCADE,
  tipo       perfil.tipo_nota NOT NULL,
  texto      text NOT NULL CHECK (char_length(texto) <= 2000),
  creado_en  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX notas_libres_perfil_idx ON perfil.notas_libres (perfil_id);

-- ===== catalogo =====
CREATE TABLE catalogo.habilidades (
  id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  nombre              text NOT NULL,
  nombre_normalizado  text NOT NULL UNIQUE,
  categoria           catalogo.categoria_habilidad NOT NULL,
  descripcion         text,
  embedding           vector(1536)
);

CREATE TABLE catalogo.habilidad_alias (
  id                 uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  habilidad_id       uuid NOT NULL REFERENCES catalogo.habilidades (id) ON DELETE CASCADE,
  alias_normalizado  text NOT NULL UNIQUE
);
CREATE INDEX habilidad_alias_habilidad_idx ON catalogo.habilidad_alias (habilidad_id);

-- perfil_habilidades va después del catálogo porque lo referencia
CREATE TABLE perfil.perfil_habilidades (
  perfil_id     uuid NOT NULL REFERENCES perfil.perfiles (id) ON DELETE CASCADE,
  habilidad_id  uuid NOT NULL REFERENCES catalogo.habilidades (id),
  nivel         smallint CHECK (nivel BETWEEN 1 AND 6),
  origen        perfil.origen_habilidad NOT NULL DEFAULT 'manual',
  evidencia     text,
  creado_en     timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (perfil_id, habilidad_id)
);
CREATE INDEX perfil_habilidades_habilidad_idx ON perfil.perfil_habilidades (habilidad_id);

-- ===== vacantes =====
CREATE TABLE vacantes.fuentes (
  id                     uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  nombre                 text NOT NULL,
  tipo                   vacantes.tipo_fuente NOT NULL,
  url_base               text,
  permitida              boolean NOT NULL DEFAULT false,
  terminos_revisados_en  date
);

CREATE TABLE vacantes.empresas (
  id           uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  nombre       text NOT NULL,
  sitio_web    text,
  descripcion  text,
  verificada   boolean NOT NULL DEFAULT false,
  creado_en    timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE vacantes.vacantes (
  id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  fuente_id       uuid NOT NULL REFERENCES vacantes.fuentes (id),
  empresa_id      uuid REFERENCES vacantes.empresas (id),
  id_externo      text,
  titulo          text NOT NULL,
  resumen         text,
  enlace_aplicar  text NOT NULL,
  estado_mx       text,
  ciudad          text,
  modalidad       vacantes.modalidad NOT NULL,
  tipo            vacantes.tipo_vacante NOT NULL,
  carreras        text[] NOT NULL DEFAULT '{}',
  estado          vacantes.estado_vacante NOT NULL DEFAULT 'vigente',
  publicada_en    timestamptz NOT NULL DEFAULT now(),
  vence_en        timestamptz,
  busqueda        tsvector GENERATED ALWAYS AS (
                    to_tsvector('spanish', coalesce(titulo, '') || ' ' || coalesce(resumen, ''))
                  ) STORED,
  embedding       vector(1536),
  creado_en       timestamptz NOT NULL DEFAULT now(),
  actualizado_en  timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT vacantes_fuente_id_externo_unico UNIQUE (fuente_id, id_externo)
);
CREATE INDEX vacantes_empresa_idx  ON vacantes.vacantes (empresa_id);
CREATE INDEX vacantes_filtros_idx  ON vacantes.vacantes (estado, modalidad, tipo);
CREATE INDEX vacantes_busqueda_idx ON vacantes.vacantes USING gin (busqueda);
CREATE INDEX vacantes_carreras_idx ON vacantes.vacantes USING gin (carreras);
CREATE INDEX vacantes_embedding_idx ON vacantes.vacantes USING hnsw (embedding vector_cosine_ops);

CREATE TABLE vacantes.vacante_habilidades (
  vacante_id    uuid NOT NULL REFERENCES vacantes.vacantes (id) ON DELETE CASCADE,
  habilidad_id  uuid NOT NULL REFERENCES catalogo.habilidades (id),
  obligatoria   boolean NOT NULL DEFAULT true,
  nivel_minimo  smallint CHECK (nivel_minimo BETWEEN 1 AND 6),
  peso          smallint NOT NULL DEFAULT 3 CHECK (peso BETWEEN 1 AND 5),
  PRIMARY KEY (vacante_id, habilidad_id)
);
CREATE INDEX vacante_habilidades_habilidad_idx ON vacantes.vacante_habilidades (habilidad_id);

-- ===== matching =====
CREATE TABLE matching.coincidencias (
  id                 uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  perfil_id          uuid NOT NULL REFERENCES perfil.perfiles (id) ON DELETE CASCADE,
  vacante_id         uuid NOT NULL REFERENCES vacantes.vacantes (id) ON DELETE CASCADE,
  porcentaje         numeric(5,2) NOT NULL CHECK (porcentaje BETWEEN 0 AND 100),
  explicacion        text,
  version_algoritmo  text NOT NULL,
  calculada_en       timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT coincidencias_perfil_vacante_unico UNIQUE (perfil_id, vacante_id)
);
CREATE INDEX coincidencias_ranking_idx ON matching.coincidencias (perfil_id, porcentaje DESC);
CREATE INDEX coincidencias_vacante_idx ON matching.coincidencias (vacante_id);

CREATE TABLE matching.gaps (
  id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  coincidencia_id     uuid NOT NULL REFERENCES matching.coincidencias (id) ON DELETE CASCADE,
  habilidad_id        uuid NOT NULL REFERENCES catalogo.habilidades (id),
  estado              matching.estado_gap NOT NULL DEFAULT 'abierto',
  marcado_incorrecto  boolean NOT NULL DEFAULT false,
  evidencia           text,
  creado_en           timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX gaps_coincidencia_idx ON matching.gaps (coincidencia_id);
CREATE INDEX gaps_habilidad_idx    ON matching.gaps (habilidad_id);

-- ===== ia =====
CREATE TABLE ia.tareas (
  id             uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  usuario_id     uuid NOT NULL REFERENCES identidad.usuarios (id) ON DELETE CASCADE,
  tipo           ia.tipo_tarea NOT NULL,
  estado         ia.estado_tarea NOT NULL DEFAULT 'en_cola',
  referencia_id  uuid,
  progreso       smallint NOT NULL DEFAULT 0 CHECK (progreso BETWEEN 0 AND 100),
  intentos       smallint NOT NULL DEFAULT 0 CHECK (intentos BETWEEN 0 AND 3),
  error          text,
  creada_en      timestamptz NOT NULL DEFAULT now(),
  iniciada_en    timestamptz,
  terminada_en   timestamptz
);
CREATE INDEX tareas_usuario_idx    ON ia.tareas (usuario_id, creada_en DESC);
CREATE INDEX tareas_pendientes_idx ON ia.tareas (estado) WHERE estado IN ('en_cola', 'procesando');

CREATE TABLE ia.registros_ia (
  id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  usuario_id      uuid REFERENCES identidad.usuarios (id) ON DELETE SET NULL,
  tarea_id        uuid REFERENCES ia.tareas (id) ON DELETE SET NULL,
  modelo          text NOT NULL,
  version_prompt  text NOT NULL,
  tokens_entrada  integer NOT NULL DEFAULT 0,
  tokens_salida   integer NOT NULL DEFAULT 0,
  costo_usd       numeric(10,6) NOT NULL DEFAULT 0,
  duracion_ms     integer,
  creado_en       timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX registros_ia_usuario_idx ON ia.registros_ia (usuario_id, creado_en);
CREATE INDEX registros_ia_tarea_idx   ON ia.registros_ia (tarea_id);

-- ===== auditoria =====
CREATE TABLE auditoria.eventos_auditoria (
  id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  actor_id    uuid,                       -- sin FK a propósito: sobrevive al borrado de la cuenta
  actor_rol   identidad.rol_usuario,
  accion      text NOT NULL,
  entidad     text NOT NULL,
  entidad_id  uuid,
  motivo      text,
  detalle     jsonb NOT NULL DEFAULT '{}'::jsonb,
  creado_en   timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX eventos_auditoria_entidad_idx ON auditoria.eventos_auditoria (entidad, entidad_id);
CREATE INDEX eventos_auditoria_actor_idx   ON auditoria.eventos_auditoria (actor_id, creado_en);

-- Solo inserción: bloquea UPDATE y DELETE en la auditoría
CREATE FUNCTION auditoria.bloquear_cambios() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
  RAISE EXCEPTION 'eventos_auditoria es de solo inserción';
END;
$$;
CREATE TRIGGER eventos_auditoria_solo_insercion
  BEFORE UPDATE OR DELETE ON auditoria.eventos_auditoria
  FOR EACH ROW EXECUTE FUNCTION auditoria.bloquear_cambios();

-- ===== actualizado_en automático =====
CREATE FUNCTION public.tocar_actualizado_en() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
  NEW.actualizado_en := now();
  RETURN NEW;
END;
$$;
CREATE TRIGGER usuarios_actualizado_en    BEFORE UPDATE ON identidad.usuarios   FOR EACH ROW EXECUTE FUNCTION public.tocar_actualizado_en();
CREATE TRIGGER estudiantes_actualizado_en BEFORE UPDATE ON perfil.estudiantes   FOR EACH ROW EXECUTE FUNCTION public.tocar_actualizado_en();
CREATE TRIGGER perfiles_actualizado_en    BEFORE UPDATE ON perfil.perfiles      FOR EACH ROW EXECUTE FUNCTION public.tocar_actualizado_en();
CREATE TRIGGER vacantes_actualizado_en    BEFORE UPDATE ON vacantes.vacantes    FOR EACH ROW EXECUTE FUNCTION public.tocar_actualizado_en();

