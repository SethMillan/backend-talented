-- Talented · Migración 0008: nivel que acredita cada curso del servicio externo

-- Idiomas: 1=A1 … 6=C2. Otras habilidades: 1=básico … 5=experto. Vacío = solo acredita que la tiene.
ALTER TABLE aprendizaje.cursos
  ADD COLUMN nivel_acreditado smallint CHECK (nivel_acreditado BETWEEN 1 AND 6),
  ADD COLUMN actualizado_en timestamptz NOT NULL DEFAULT now();

CREATE TRIGGER cursos_actualizado_en BEFORE UPDATE ON aprendizaje.cursos
  FOR EACH ROW EXECUTE FUNCTION public.tocar_actualizado_en();

CREATE INDEX insignias_codigo_publicas_idx ON aprendizaje.insignias (codigo_verificacion) WHERE publica;
