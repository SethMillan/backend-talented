-- Talented · Migración 0011: sector y tamaño de las empresas

CREATE TYPE vacantes.sector_empresa AS ENUM (
  'tecnologia', 'manufactura', 'servicios', 'comercio', 'salud', 'educacion',
  'gobierno', 'construccion', 'agroindustria', 'energia', 'finanzas', 'otro'
);

-- Estratificación oficial en México por número de empleados (DOF 30/06/2009):
-- micro 1–10, pequeña 11–50, mediana 51–250, grande más de 250
CREATE TYPE vacantes.tamano_empresa AS ENUM ('micro', 'pequena', 'mediana', 'grande');

ALTER TABLE vacantes.empresas
  ADD COLUMN sector vacantes.sector_empresa,
  ADD COLUMN tamano vacantes.tamano_empresa;

CREATE INDEX empresas_sector_tamano_idx ON vacantes.empresas (sector, tamano) WHERE estado = 'activa';
