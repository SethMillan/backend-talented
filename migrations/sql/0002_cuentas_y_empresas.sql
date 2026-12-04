-- Talented · Migración 0002: ajustes de cuentas, empresas y vacantes para las vistas del MVP

-- Cuentas: nombre visible, proveedor con que se registró y último acceso (panel de administración)
CREATE TYPE identidad.proveedor_auth AS ENUM ('google', 'correo');
ALTER TABLE identidad.usuarios
  ADD COLUMN nombre text,
  ADD COLUMN proveedor_auth identidad.proveedor_auth,
  ADD COLUMN ultimo_acceso_en timestamptz;
CREATE INDEX usuarios_ultimo_acceso_idx ON identidad.usuarios (ultimo_acceso_en);

-- Empresas: estado (para suspenderlas) y ubicación
CREATE TYPE vacantes.estado_empresa AS ENUM ('activa', 'suspendida');
ALTER TABLE vacantes.empresas
  ADD COLUMN estado vacantes.estado_empresa NOT NULL DEFAULT 'activa',
  ADD COLUMN ubicacion text;

-- Usuarios que administran una empresa (registro como empresa)
CREATE TABLE vacantes.empresa_miembros (
  empresa_id  uuid NOT NULL REFERENCES vacantes.empresas (id) ON DELETE CASCADE,
  usuario_id  uuid NOT NULL REFERENCES identidad.usuarios (id) ON DELETE CASCADE,
  cargo       text,
  creado_en   timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (empresa_id, usuario_id)
);
CREATE INDEX empresa_miembros_usuario_idx ON vacantes.empresa_miembros (usuario_id);

-- Vacantes: se pueden pausar; las publicadas por empresas guardan quién las publicó y su descripción completa
ALTER TYPE vacantes.estado_vacante ADD VALUE IF NOT EXISTS 'pausada' AFTER 'vigente';
ALTER TABLE vacantes.vacantes
  ADD COLUMN descripcion text,
  ADD COLUMN publicada_por uuid REFERENCES identidad.usuarios (id) ON DELETE SET NULL;
