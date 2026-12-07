-- Talented · Migración 0007: fuentes de vacantes y búsqueda por empresa

-- Un nombre por fuente para poder buscarlas desde los importadores
ALTER TABLE vacantes.fuentes ADD CONSTRAINT fuentes_nombre_unico UNIQUE (nombre);

INSERT INTO vacantes.fuentes (nombre, tipo, url_base, permitida, terminos_revisados_en) VALUES
  ('Talented',  'directa', NULL,                       true, '2026-12-04'),
  ('Adzuna',    'api',     'https://api.adzuna.com',   true, '2026-12-04'),
  ('Jooble',    'api',     'https://jooble.org/api',   true, '2026-12-04');

-- Los importadores buscan la empresa por nombre normalizado antes de crearla
ALTER TABLE vacantes.empresas ADD COLUMN nombre_normalizado text;
UPDATE vacantes.empresas
  SET nombre_normalizado = lower(translate(nombre, 'ÁÉÍÓÚÜÑáéíóúüñ', 'AEIOUUNaeiouun'));
CREATE INDEX empresas_nombre_normalizado_idx ON vacantes.empresas (nombre_normalizado);

-- Listados por estado y fecha
CREATE INDEX vacantes_publicada_idx ON vacantes.vacantes (estado, publicada_en DESC);
