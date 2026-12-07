# Integración con el servicio de cursos con IA

Este documento es el acuerdo entre el **servicio de cursos** (lo desarrolla otro equipo) y el **backend de Talented**. El servicio de cursos genera y califica los cursos; Talented guarda la referencia del curso, emite la insignia y actualiza el perfil del estudiante.

## Autenticación

Cada petición lleva el encabezado `X-API-Key` con la llave compartida. En Talented esa llave se configura con la variable `SERVICIO_CURSOS_API_KEY`.

- No se usan tokens de usuario en estas rutas.
- La llave se comparte por un canal privado y nunca se sube a un repositorio.
- Sin llave, o con una incorrecta, la respuesta es `401`. Si Talented no tiene la llave configurada, responde `503`.

## Flujo

1. Cuando el servicio crea o cambia un curso, lo registra en Talented con `PUT /integraciones/cursos/{id_externo}`. Se puede repetir sin duplicar.
2. Cuando un estudiante aprueba un curso, el servicio emite la insignia con `POST /integraciones/insignias`.
3. Talented valida la calificación mínima, guarda la insignia (una por estudiante y curso) y agrega la habilidad al perfil con origen `insignia`. Si el curso acredita un nivel, lo sube, pero nunca baja uno que el estudiante ya tenía. Con eso se recalcula la coincidencia con las vacantes.

## 1. Registrar o actualizar un curso

`PUT /integraciones/cursos/{id_externo}`

`id_externo` es el identificador del curso en el servicio de cursos.

```json
{
  "titulo": "Fundamentos de Docker",
  "descripcion": "Imágenes, contenedores, volúmenes y Compose",
  "habilidad": "docker",
  "nivel_acreditado": 2,
  "calificacion_minima": 80,
  "generado_por_ia": true,
  "estado": "activo",
  "video_url": "https://www.youtube.com/watch?v=XXXXXXXXXXX",
  "lecciones": [
    { "titulo": "¿Qué es un contenedor?", "video_url": "https://youtu.be/XXXXXXXXXXX", "duracion_min": 8 },
    { "titulo": "Imágenes y Dockerfile", "video_url": "https://vimeo.com/123456789", "duracion_min": 12 },
    { "titulo": "Ejercicio práctico", "duracion_min": 20 }
  ]
}
```

| Campo | Obligatorio | Descripción |
| --- | --- | --- |
| `titulo` | sí | Nombre del curso |
| `habilidad` o `habilidad_id` | uno de los dos | Habilidad que acredita. Puede ser el nombre o un alias del catálogo (`docker`, `english`, `js`) o el id de `GET /habilidades` |
| `nivel_acreditado` | no | Idiomas: 1=A1 … 6=C2. Otras habilidades: 1=básico, 2=intermedio, 3=avanzado, 4=profesional, 5=experto. Si se omite, solo acredita que tiene la habilidad |
| `calificacion_minima` | no (80) | Calificación mínima para emitir la insignia |
| `estado` | no (`activo`) | `retirado` impide emitir nuevas insignias de ese curso |
| `video_url` | no | Video principal del curso. Solo enlaces `https` de YouTube o Vimeo |
| `lecciones` | no | Lista ordenada (máximo 50) con `titulo`, `video_url` opcional (YouTube o Vimeo) y `duracion_min` opcional. Al actualizar el curso, la lista se reemplaza completa |

**Videos.** Talented guarda el enlace original. Al consultar el curso (`GET /cursos/{id_externo}`) devuelve además un `embed_url` para incrustarlo en un `<iframe>`. Los videos de YouTube se incrustan desde `youtube-nocookie.com`, que no rastrea al estudiante hasta que reproduce el video. Los videos de Vimeo privados que dependen de un parámetro `h=` no se soportan todavía.

**Respuestas:** `200` con el curso y `"nuevo": true/false`, o `422` si la habilidad no está en el catálogo.

## 2. Emitir una insignia

`POST /integraciones/insignias`

```json
{
  "curso_id_externo": "doc-1",
  "estudiante": { "auth_user_id": "3f0c…-uuid-de-neon-auth" },
  "resultado": 92.5,
  "contenido_cubierto": "Imágenes, contenedores, volúmenes",
  "aprobado_en": "2026-12-06T18:30:00-06:00"
}
```

| Campo | Obligatorio | Descripción |
| --- | --- | --- |
| `curso_id_externo` | sí | El mismo `id_externo` con que se registró el curso |
| `estudiante.auth_user_id` o `estudiante.correo` | uno de los dos | Identifica al estudiante. Se recomienda `auth_user_id`, que es el `sub` del token de Neon Auth y es el mismo en los dos sistemas |
| `resultado` | sí | Calificación de 0 a 100 |
| `contenido_cubierto` | no | Temas que cubrió el curso; el estudiante los ve en su insignia |
| `aprobado_en` | no | Fecha de aprobación; si se omite, se usa la fecha actual |

**Respuesta `200`:**

```json
{
  "insignia_id": "…",
  "nueva": true,
  "codigo_verificacion": "5d60e874e3a64921",
  "resultado": 92.5,
  "emitida_en": "2026-12-06T18:30:00-06:00",
  "habilidad": "Docker",
  "nivel_acreditado": 2
}
```

Si el estudiante vuelve a aprobar el mismo curso, no se crea otra insignia: se conserva el mejor resultado (`"nueva": false`).

**Errores:**

| Código | Cuándo |
| --- | --- |
| `404` | El curso no está registrado, o no hay un estudiante con ese identificador |
| `409` | El curso está retirado, o la cuenta del estudiante no está activa |
| `422` | El resultado no alcanza la calificación mínima, o falta un campo |

## Prueba rápida con curl

```bash
curl -X PUT http://localhost:8000/integraciones/cursos/doc-1 \
  -H "X-API-Key: $SERVICIO_CURSOS_API_KEY" -H "Content-Type: application/json" \
  -d '{"titulo":"Fundamentos de Docker","habilidad":"docker","nivel_acreditado":2}'

curl -X POST http://localhost:8000/integraciones/insignias \
  -H "X-API-Key: $SERVICIO_CURSOS_API_KEY" -H "Content-Type: application/json" \
  -d '{"curso_id_externo":"doc-1","estudiante":{"correo":"ana@test.com"},"resultado":92}'
```
