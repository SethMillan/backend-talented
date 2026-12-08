-- Talented · Migración 0010: aclaraciones en la moderación de reseñas

-- Cuando el moderador pide una aclaración, el autor de la reseña la responde antes de la decisión final
ALTER TABLE reputacion.reportes_resena
  ADD COLUMN aclaracion_pregunta text CHECK (char_length(aclaracion_pregunta) <= 1000),
  ADD COLUMN aclaracion_respuesta text CHECK (char_length(aclaracion_respuesta) <= 2000),
  ADD COLUMN aclaracion_respondida_en timestamptz;
