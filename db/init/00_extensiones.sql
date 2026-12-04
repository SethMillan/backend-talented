-- Se ejecuta una sola vez, cuando el contenedor crea la base de datos por primera vez.
-- Activa las mismas extensiones que usa Neon en producción.
CREATE EXTENSION IF NOT EXISTS citext;
CREATE EXTENSION IF NOT EXISTS vector;
