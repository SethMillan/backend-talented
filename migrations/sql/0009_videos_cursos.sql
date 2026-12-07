-- Talented · Migración 0009: video y lecciones de los cursos del servicio externo

-- video_url: video principal (YouTube o Vimeo). lecciones: [{"titulo", "video_url", "duracion_min"}] en orden
ALTER TABLE aprendizaje.cursos
  ADD COLUMN video_url text,
  ADD COLUMN lecciones jsonb NOT NULL DEFAULT '[]'::jsonb
    CHECK (jsonb_typeof(lecciones) = 'array');
