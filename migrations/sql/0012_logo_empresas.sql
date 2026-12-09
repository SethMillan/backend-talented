-- Talented · Migración 0012: logo de las empresas
-- El archivo se guarda en el almacén como logos/{empresa_id}.webp; esta fecha sirve para saber si hay logo
-- y para que el navegador no muestre una versión vieja en caché.
ALTER TABLE vacantes.empresas ADD COLUMN logo_actualizado_en timestamptz;
