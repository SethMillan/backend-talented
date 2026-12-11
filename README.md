# Talented · Backend

API de **Talented**, la plataforma que conecta a estudiantes y recién egresados del TecNM con residencias profesionales, prácticas y primeros empleos. Les dice qué tanto encajan en cada vacante, qué les falta para calificar (la *brecha* o *gap*) y les ayuda a cerrarla.

> **Estado:** MVP en desarrollo. Ya funcionan identidad, perfil y CV, vacantes, coincidencias, insignias, CV adaptado, empresas, reseñas, autoconocimiento (Big Five) y el panel de administración. Lo que falta está en [Próximos cambios](#próximos-cambios).

## Contenido

- [Stack](#stack)
- [Cómo levantarlo en local](#cómo-levantarlo-en-local)
- [Variables de entorno](#variables-de-entorno)
- [Estructura del proyecto](#estructura-del-proyecto)
- [Endpoints](#endpoints)
- [Integraciones externas](#integraciones-externas)
- [Seguridad y privacidad](#seguridad-y-privacidad)
- [Limitaciones conocidas](#limitaciones-conocidas)
- [Próximos cambios](#próximos-cambios)
- [Convención de commits](#convención-de-commits)

## Stack

| Pieza | Tecnología |
| --- | --- |
| API | Python 3.12 · FastAPI |
| Base de datos | PostgreSQL 18 con `pgvector` y `citext`: **Neon** en la nube y **Docker** para pruebas locales |
| Acceso a datos y migraciones | SQLAlchemy 2 (psycopg 3) · Alembic con migraciones en SQL |
| Autenticación | **Neon Auth** (Better Auth) con Google y correo; la API solo valida el JWT con las llaves públicas (JWKS) |
| PDF e imágenes | pypdf (leer el CV) · reportlab (generar el CV adaptado) · Pillow (logos) |
| Llamadas a APIs externas | httpx |
| Contenedores | Docker Compose (servicios `db` y `api`) |

## Cómo levantarlo en local

**Requisitos:** Docker Desktop y Git.

```bash
git clone https://github.com/SethMillan/backend-talented.git
cd backend-talented
cp .env.example .env                  # en PowerShell: copy .env.example .env
docker compose up -d --build          # levanta Postgres (db) y la API (api)
docker compose exec api alembic upgrade head   # crea las tablas y carga el catálogo
```

- Documentación interactiva (Swagger): <http://localhost:8000/docs>
- Salud de la API y la base: <http://localhost:8000/salud>
- Conexión directa a la base: `postgresql://talented:talented_local@localhost:5432/talented`

La API recarga sola al editar el código en `app/`. Si cambias `requirements.txt`, vuelve a ejecutar `docker compose up -d --build`.

### Probar sin frontend (tokens de prueba)

Con `AUTH_MODO_DEV=true` existe `POST /auth/dev/token`, que emite un token firmado localmente. El mismo correo siempre corresponde al mismo usuario.

1. En `/docs`, llama `POST /auth/dev/token` con `{"correo": "ana@test.com", "nombre": "Ana"}`.
2. Copia el `access_token`, pégalo en **Authorize** y dale **Authorize**.
3. La primera vez, regístrate con `POST /registro` como `estudiante` o `empresa`.

Los tokens de prueba duran 8 horas. **En producción `AUTH_MODO_DEV` debe ser `false`.**

Para nombrar administradores (la cuenta debe estar registrada):

```bash
docker compose exec api python -m app.modulos.admin promover correo@dominio.com
docker compose exec api python -m app.modulos.admin degradar correo@dominio.com estudiante
```

### Migraciones

```bash
docker compose exec api alembic upgrade head   # aplica las pendientes
docker compose exec api alembic current        # versión actual (hoy: 0014)
docker compose exec api alembic downgrade -1   # revierte la última
```

| Migración | Contenido |
| --- | --- |
| 0001 | Esquema inicial: identidad, perfil, catálogo, vacantes, matching, IA y auditoría |
| 0002 | Cuentas de empresa, estados de empresa y vacante, nombre y proveedor del usuario |
| 0003 | Cursos externos, insignias y CV adaptados |
| 0004 | Reseñas de empresas y sus reportes |
| 0005 | Evaluaciones Big Five |
| 0006 | Catálogo base: 62 habilidades e idiomas y 65 alias |
| 0007 | Fuentes de vacantes (Talented, Adzuna y Jooble) |
| 0008 | Nivel que acredita cada curso del servicio externo |
| 0009 | Video principal y lecciones de los cursos |
| 0010 | Aclaraciones en la moderación de reseñas |
| 0011 | Sector y tamaño de las empresas |
| 0012 | Logo de las empresas |
| 0013 | Seguimiento de candidatos por vacante (nuevo, guardado, descartado) |
| 0014 | Postulaciones de estudiantes e invitaciones de empresas a postularse |

> **Neon:** las ramas `production` y `development` del proyecto `TALENTED` ya tienen el esquema completo, hasta la migración 0014, y la tabla `alembic_version` registrada. Para que la API (y Alembic) usen Neon en lugar del Postgres de Docker, pega la cadena de conexión de la rama en `DATABASE_URL` dentro de tu `.env` (consola de Neon > **Connect**; se acepta tal cual, con `postgresql://` y `sslmode=require`) y ejecuta `docker compose up -d`. Para volver a la base local, deja esa variable vacía. Las migraciones futuras se aplican igual, con `alembic upgrade head`; conviene probarlas primero en `development`.

## Variables de entorno

Se definen en `.env`; la plantilla es `.env.example`. **El `.env` nunca se sube al repositorio.**

| Variable | Para qué sirve |
| --- | --- |
| `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`, `POSTGRES_PORT` | Base de datos local en Docker |
| `DATABASE_URL` | Opcional: cadena de conexión de otra base (por ejemplo, Neon), tal como la da la consola. Si tiene valor, la API y Alembic la usan; si está vacía, se conectan al Postgres de Docker con las variables `POSTGRES_*`. `GET /salud` muestra a qué servidor está conectada (también se acepta el nombre anterior, `DATABASE_URL_EXTERNA`) |
| `API_PORT` | Puerto de la API (8000 por defecto) |
| `AUTH_JWKS_URL` | Llaves públicas de Neon Auth para validar los tokens |
| `AUTH_MODO_DEV`, `AUTH_SECRETO_DEV` | Tokens de prueba locales (solo desarrollo) |
| `ADZUNA_APP_ID`, `ADZUNA_APP_KEY` | Importación de vacantes desde Adzuna (opcional) |
| `JOOBLE_API_KEY` | Importación de vacantes desde Jooble (opcional) |
| `SERVICIO_CURSOS_API_KEY` | Llave con la que el servicio de cursos llama a `/integraciones` |
| `URL_PUBLICA_API` | Dirección pública de la API, para los enlaces de verificación de insignias que salen en el PDF (por defecto `http://localhost:8000`) |

## Estructura del proyecto

```
app/
  core/            configuración, base de datos, seguridad (JWT), cuenta actual y roles,
                   auditoría, almacenamiento de archivos y utilidades de texto
  modulos/
    salud/         estado de la API
    identidad/     registro y cuenta
    perfil/        perfil, estudios, experiencia, habilidades, CV y extracción
    catalogo/      catálogo de habilidades
    vacantes/      vacantes, publicación por empresas e importadores (Adzuna, Jooble)
    matching/      cálculo de coincidencia y brechas
    aprendizaje/   cursos del servicio externo, insignias e integración (llave de servicio)
    cv_adaptado/   CV generado a partir del perfil, enfocado en una vacante, y su PDF
    empresas/      directorio de empresas, reseñas y reportes
    admin/         métricas, vacantes, usuarios, empresas, moderación, cursos y auditoría
    autoconocimiento/  cuestionario Big Five (IPIP-50), calificación y consentimientos
migrations/        Alembic: versions/ (Python) y sql/ (el SQL de cada migración)
db/init/           extensiones que se crean al iniciar Postgres en Docker
```

En la base, cada módulo tiene su propio esquema: `identidad`, `perfil`, `catalogo`, `vacantes`, `matching`, `ia`, `auditoria`, `aprendizaje`, `cv`, `reputacion` y `autoconocimiento`.

## Endpoints

Todas las rutas, salvo `/salud`, `/auth/dev/token`, `/insignias/verificar/{codigo}` y las de `/integraciones`, piden el encabezado `Authorization: Bearer <token>`. La columna **Quién** indica qué cuenta puede usarla:

- **token:** cualquier token válido, aunque la cuenta no esté registrada.
- **registrado:** cualquier cuenta registrada y activa.
- **estudiante**, **empresa** o **admin:** solo ese rol.

El detalle de cada campo está en `/docs`.

### Sistema e identidad

| Método | Ruta | Quién | Qué hace |
| --- | --- | --- | --- |
| GET | `/salud` | público | Estado de la API, versión de Postgres y extensiones |
| POST | `/auth/dev/token` | público (solo en modo desarrollo) | Emite un token de prueba |
| GET | `/yo` | token | Datos del token y si la cuenta ya está registrada |
| POST | `/registro` | token | Alta como estudiante o empresa; exige aceptar el aviso de privacidad |
| GET | `/cuenta` | registrado | Cuenta actual; responde 403 si está suspendida o sin registro |

### Perfil del estudiante

| Método | Ruta | Quién | Qué hace |
| --- | --- | --- | --- |
| GET | `/perfil` | estudiante | Perfil completo: datos académicos, estudios, experiencia, habilidades, idiomas, insignias y casillas de visibilidad |
| PATCH | `/perfil` | estudiante | Edita resumen y datos académicos; marca los datos como revisados |
| PUT | `/perfil/visibilidad` | estudiante | Elige qué secciones pueden ver las empresas y si comparte su correo (`contacto`, apagado por defecto) |
| POST · PUT · DELETE | `/perfil/estudios[/{id}]` | estudiante | Agrega, reemplaza o borra un estudio |
| POST · PUT · DELETE | `/perfil/experiencias[/{id}]` | estudiante | Agrega, reemplaza o borra una experiencia |
| PUT · DELETE | `/perfil/habilidades/{habilidad_id}` | estudiante | Asigna o quita una habilidad; los idiomas llevan nivel MCER (1=A1 … 6=C2) |

### CV

| Método | Ruta | Quién | Qué hace |
| --- | --- | --- | --- |
| POST | `/perfil/cv` | estudiante | Sube el CV en PDF (máximo 5 MB); queda como el actual |
| GET | `/perfil/cv` | estudiante | Historial de CV subidos |
| GET | `/perfil/cv/{id}/archivo` | estudiante | Descarga un CV |
| DELETE | `/perfil/cv/{id}` | estudiante | Borra un CV y su archivo |
| POST | `/perfil/cv/procesar` | estudiante | Lee el CV actual y llena habilidades, idiomas, estudios y experiencia para que el estudiante los revise |

### Catálogo y vacantes

| Método | Ruta | Quién | Qué hace |
| --- | --- | --- | --- |
| GET | `/habilidades?q=&categoria=` | registrado | Busca habilidades por nombre o alias (sin importar acentos) |
| GET | `/vacantes` | registrado | Vacantes vigentes con filtros: texto, estado, ciudad, modalidad, tipo (residencia, prácticas o primer empleo), carrera y habilidad. Para estudiantes incluye el % de coincidencia y permite `ordenar=coincidencia` y `minimo_coincidencia` |
| GET | `/vacantes/{id}` | registrado | Detalle con descripción, empresa, habilidades requeridas y enlace para aplicar (indica si es de LinkedIn) |

### Postulaciones e invitaciones

| Método | Ruta | Quién | Qué hace |
| --- | --- | --- | --- |
| GET | `/vacantes/{id}/postulacion` | estudiante | Si se postuló a la vacante y si la empresa lo invitó |
| POST | `/vacantes/{id}/postulacion` | estudiante | Registra la postulación (solo vacantes vigentes; si la había retirado, la reactiva) y regresa el enlace para completar la solicitud |
| DELETE | `/vacantes/{id}/postulacion` | estudiante | Retira la postulación |
| GET | `/postulaciones` | estudiante | Sus postulaciones con la vacante, la empresa y su % de coincidencia |
| GET | `/invitaciones` | estudiante | Invitaciones de empresas a postularse |
| PUT | `/invitaciones/{id}/vista` | estudiante | Marca una invitación como vista |
| POST | `/empresa/candidatos/{estudiante_id}/invitacion` | empresa | Invita a un candidato a postularse a una vacante vigente propia; solo si el estudiante comparte su correo (si no, 403). Una invitación por vacante y estudiante |

### Vacantes de la empresa

| Método | Ruta | Quién | Qué hace |
| --- | --- | --- | --- |
| GET | `/empresa/vacantes` | empresa | Vacantes de la empresa |
| GET | `/empresa/vacantes/{id}` | empresa | Detalle de una vacante propia en cualquier estado (incluidas pausadas y retiradas), con sus habilidades |
| POST | `/empresa/vacantes` | empresa | Publica una vacante con sus habilidades requeridas; si no se indica fecha, vence en 60 días |
| PUT | `/empresa/vacantes/{id}` | empresa | Edita una vacante |
| PATCH | `/empresa/vacantes/{id}/estado` | empresa | Pausa, reanuda o retira una vacante |
| GET | `/empresa/candidatos` | empresa | Estudiantes que coinciden con sus vacantes (filtros `vacante_id`, `estado`, `minimo`, `postulados`), primero quienes se postularon; solo con lo que cada uno dejó visible; `conteo` por seguimiento y de postulados |
| GET | `/empresa/candidatos/{estudiante_id}?vacante_id=` | empresa | Perfil del candidato filtrado por su visibilidad, insignias públicas, coincidencia (cumplidas y brechas), si se postuló o ya fue invitado, su correo solo si lo comparte y, si lo compartió, el nivel de cada rasgo del Big Five |
| PUT | `/empresa/candidatos/{estudiante_id}/seguimiento` | empresa | Marca al candidato como nuevo, guardado o descartado para una vacante (privado de la empresa) |

### Coincidencias

| Método | Ruta | Quién | Qué hace |
| --- | --- | --- | --- |
| GET | `/vacantes/{id}/coincidencia` | estudiante | Porcentaje de coincidencia, habilidades cumplidas y brechas (falta, nivel insuficiente o nivel sin confirmar) |
| PATCH | `/coincidencias/brechas/{id}` | estudiante | Marca una brecha como incorrecta |
| GET | `/coincidencias/recomendadas` | estudiante | Vacantes con mayor coincidencia |

Cada brecha incluye `cursos_sugeridos`: los cursos activos que acreditan esa habilidad.

### Insignias y cursos

| Método | Ruta | Quién | Qué hace |
| --- | --- | --- | --- |
| GET | `/insignias` | estudiante | Insignias del estudiante: habilidad, curso, resultado, fecha y código de verificación |
| PATCH | `/insignias/{id}` | estudiante | Hace pública o privada una insignia |
| GET | `/insignias/verificar/{codigo}` | público | Confirma una insignia pública (para que un tercero la valide) |
| GET | `/cursos?habilidad_id=` | registrado | Cursos activos del servicio de cursos, con número de lecciones y si tienen video |
| GET | `/cursos/{id_externo}` | registrado | Curso con su video principal y lecciones; cada video trae `embed_url` para incrustarlo |

Los videos solo pueden ser de YouTube o Vimeo (`https`). La API los convierte en una URL para incrustar en un `<iframe>`; los de YouTube usan `youtube-nocookie.com`, que no rastrea al estudiante hasta que reproduce el video. Talented no aloja videos.

**Cómo se calcula** (versión `reglas-v1`):
- 85% del porcentaje sale de las habilidades: cada una pesa según su importancia (1–5) y vale 1.5 veces más si es obligatoria. Cuenta completa si el estudiante tiene el nivel pedido, proporcional si tiene menos, 70% si no tiene nivel registrado y 0 si no la tiene.
- 15% sale de la carrera. Si la vacante no pide una carrera en particular, se da completo.
- Solo se recalcula cuando cambian el perfil o la vacante.

### Autoconocimiento (Big Five)

| Método | Ruta | Quién | Qué hace |
| --- | --- | --- | --- |
| GET | `/autoconocimiento/estado` | estudiante | Qué falta para contestar (fecha de nacimiento, consentimientos) y cuántas evaluaciones hay |
| POST | `/autoconocimiento/consentimiento` | estudiante | Consentimiento expreso para tratar datos sensibles |
| GET | `/autoconocimiento/cuestionario` | estudiante | Las 50 afirmaciones y la escala del 1 al 5 (sin decir a qué rasgo pertenece cada una, para no sesgar) |
| POST | `/autoconocimiento/evaluaciones` | estudiante | Califica las 50 respuestas: cinco rasgos de 0 a 100, nivel (bajo, medio o alto) e interpretación |
| GET | `/autoconocimiento/evaluaciones[/{id}]` | estudiante | Historial y detalle, con aviso si las respuestas parecen poco cuidadosas |
| DELETE | `/autoconocimiento/evaluaciones/{id}` | estudiante | Borra una evaluación |
| POST | `/autoconocimiento/consentimiento-tutor` | estudiante menor de 18 | La madre, padre o tutor autoriza el cuestionario |
| POST | `/autoconocimiento/consentimiento/revocar` | estudiante | Retira el consentimiento y borra todas sus evaluaciones |
| PATCH | `/autoconocimiento/evaluaciones/{id}/compartir` | estudiante | Comparte con empresas solo el nivel de cada rasgo (nunca puntajes ni respuestas); solo una evaluación a la vez |

**Cómo se califica:** se usa el IPIP-50 (Goldberg, 1992), cuyas afirmaciones son de dominio público, con una traducción propia que está en `app/modulos/autoconocimiento/ipip50_es.json`. Cada rasgo tiene 10 afirmaciones; en las invertidas, la respuesta se cuenta como `6 − respuesta`. La suma (de 10 a 50) se convierte a escala 0–100 con `(suma − 10) / 40 × 100`. El cálculo se hace en el servidor, sin APIs externas.

**Privacidad:** los resultados son privados. No los ve el administrador, no entran en las coincidencias con vacantes y la bitácora registra que hubo una evaluación, pero no guarda respuestas ni puntajes.

### Integración con el servicio de cursos

Estas rutas no usan token de usuario: piden el encabezado `X-API-Key`. El formato completo está en [docs/INTEGRACION_CURSOS.md](docs/INTEGRACION_CURSOS.md).

| Método | Ruta | Quién | Qué hace |
| --- | --- | --- | --- |
| PUT | `/integraciones/cursos/{id_externo}` | servicio de cursos | Registra o actualiza un curso: habilidad, nivel que acredita, calificación mínima, video y lecciones |
| POST | `/integraciones/insignias` | servicio de cursos | Emite la insignia de un curso aprobado; agrega la habilidad al perfil y sube el nivel sin bajar el que ya tenía |

### CV adaptado

| Método | Ruta | Quién | Qué hace |
| --- | --- | --- | --- |
| POST | `/cv-adaptados` | estudiante | Genera un borrador con el perfil y las insignias; con `vacante_id`, pone primero lo que pide la vacante |
| GET | `/cv-adaptados` | estudiante | CV generados, con versión y estado (borrador o aprobado) |
| GET | `/cv-adaptados/{id}` | estudiante | Contenido completo del CV |
| PUT | `/cv-adaptados/{id}` | estudiante | Edita un borrador (resumen, quitar o reordenar entradas) |
| POST | `/cv-adaptados/{id}/aprobar` | estudiante | Aprueba el CV; ya no se puede editar |
| DELETE | `/cv-adaptados/{id}` | estudiante | Borra el CV y su PDF |
| GET | `/cv-adaptados/{id}/pdf` | estudiante | Descarga el PDF; si es borrador lleva la marca "BORRADOR", y si está aprobado se genera una vez y se reutiliza |

El CV solo usa datos que el estudiante ya tiene en su perfil: **adaptar significa ordenar y resaltar, nunca inventar**. Las habilidades que pide la vacante van primero y en negritas, las acreditadas con insignia se marcan y las experiencias que mencionan esas habilidades suben.

### Empresas y reseñas

| Método | Ruta | Quién | Qué hace |
| --- | --- | --- | --- |
| GET | `/empresas` | registrado | Empresas activas con calificación promedio, promedios por categoría y vacantes vigentes; filtros por nombre, ubicación, sector y tamaño; orden por calificación, vacantes o nombre |
| GET | `/empresas/opciones` | público | Sectores y tamaños válidos con su etiqueta, para formularios y filtros |
| GET | `/empresas/{id}/logo` | público | Logo de la empresa (WebP de 256×256), para usarlo directo en un `<img>` |
| PUT · DELETE | `/empresa/logo` | empresa | Sube (PNG, JPG o WebP de hasta 1 MB) o quita el logo; el directorio, el perfil y el detalle de las vacantes traen `logo_url` |
| GET | `/empresas/{id}` | registrado | Detalle de la empresa con sus promedios y vacantes vigentes |
| GET · PUT | `/empresa/perfil` | empresa | Consulta o edita los datos de la propia empresa (nombre, sitio web, ubicación, descripción, sector y tamaño) |

El **tamaño** sigue la estratificación oficial en México por número de empleados: micro (1 a 10), pequeña (11 a 50), mediana (51 a 250) y grande (más de 250). El **sector** es una lista cerrada (tecnología, manufactura, servicios, comercio, salud, educación, gobierno, construcción, agroindustria, energía, finanzas u otro) para que los filtros sean confiables.
| GET | `/empresas/{id}/resenas` | registrado | Reseñas publicadas; el autor aparece solo como "Estudiante de {carrera}" |
| POST | `/empresas/{id}/resenas` | estudiante | Una reseña por empresa: clima laboral, estabilidad, crecimiento y trato en el proceso (1 a 5) y comentario opcional |
| GET | `/resenas/mias` | estudiante | Reseñas propias y su estado |
| PUT · DELETE | `/resenas/{id}` | estudiante (autor) | Edita o borra la reseña propia |
| POST | `/resenas/{id}/reportes` | registrado | Reporta una reseña (ofensiva, falsa, datos personales, spam u otro) con una explicación; la revisa un administrador |
| GET | `/resenas/reportes/mios` | registrado | Reportes propios y su estado |

### Administración

Todas estas rutas son solo para el rol administrador. Las acciones que cambian algo piden un `motivo`, que queda en la bitácora de auditoría.

| Método | Ruta | Qué hace |
| --- | --- | --- |
| GET | `/admin/metricas` | Panel: usuarios por rol, estado y tipo de registro; registros de los últimos 30 días; vacantes por estado, fuente y tipo; CV subidos y procesados; coincidencia promedio; insignias; reseñas y reportes pendientes |
| GET | `/admin/vacantes` | Todas las vacantes, en cualquier estado, con filtros por estado, fuente, empresa y texto |
| GET | `/admin/vacantes/{id}` | Detalle con la empresa y quién la publicó |
| PATCH | `/admin/vacantes/{id}/estado` | Pausar, reactivar, marcar como vencida o retirar. Si se reactiva una vencida, se le dan 30 días más |
| DELETE | `/admin/vacantes/{id}` | Elimina la vacante (con motivo) |
| GET | `/admin/vacantes/{id}/candidatos` | Estudiantes ordenados por coincidencia con la vacante |
| GET | `/admin/usuarios` | Nombre, correo, rol, tipo de registro (Google o correo), estado, % de perfil completo y empresa; filtros por rol, estado (por ejemplo, `suspendido`), texto y % mínimo de perfil |
| GET | `/admin/usuarios/{id}` | Perfil completo: estudiante (perfil, CV y reseñas) o empresa, más sus consentimientos |
| PATCH | `/admin/usuarios/{id}/estado` | Suspender o reactivar una cuenta (no la propia) |
| GET | `/admin/empresas` | Empresas con miembros, vacantes, reseñas y reportes pendientes |
| PATCH | `/admin/empresas/{id}/estado` | Suspender una empresa: oculta sus vacantes y le impide publicar |
| PATCH | `/admin/empresas/{id}/verificacion` | Marcar la empresa como verificada |
| GET | `/admin/moderacion/reportes` | Reportes pendientes con la reseña completa, su autor y quién reportó; primero las reseñas con más reportes |
| POST | `/admin/moderacion/reportes/{id}/decision` | `pedir_aclaracion` (el autor recibe la pregunta), `mantener` o `eliminar`; las dos últimas resuelven todos los reportes pendientes de esa reseña |
| GET | `/admin/cursos` | Cursos de IA en cualquier estado, con insignias emitidas y resultado promedio |
| PATCH | `/admin/cursos/{id}/estado` | Retirar o activar un curso; las insignias ya emitidas se conservan |
| GET | `/admin/auditoria` | Bitácora filtrable por acción (prefijo), entidad, persona y fechas |
| GET | `/admin/auditoria/acciones` | Acciones registradas y cuántas veces ocurrieron |
| POST | `/admin/importaciones/{adzuna\|jooble}` | Importa vacantes de esa bolsa, descarta las que no son para estudiantes y marca como vencidas las que ya pasaron |

El autor de una reseña reportada responde las aclaraciones con `GET /resenas/aclaraciones` y `POST /resenas/aclaraciones/{reporte_id}`; no ve quién lo reportó.

La importación también se puede lanzar desde la consola, por ejemplo para un cron:

```bash
docker compose exec api python -m app.modulos.vacantes.importadores adzuna
```

## Integraciones externas

| Servicio | Para qué | Estado |
| --- | --- | --- |
| **Neon** (Postgres) | Base de datos en la nube | Proyecto `TALENTED`; ramas `production` y `development` al día con la migración 0014 |
| **Neon Auth** | Inicio de sesión con Google y correo | Activo en la rama de desarrollo; la API valida el JWT |
| **Adzuna API** (México) | Importar vacantes de prácticas y primer empleo | Listo; necesita `ADZUNA_APP_ID` y `ADZUNA_APP_KEY` (gratis en developer.adzuna.com) |
| **Jooble API** (México) | Importar vacantes | Listo; necesita `JOOBLE_API_KEY` (gratis en jooble.org/api/about). Solo entrega un fragmento de la descripción y la llave tiene un límite de peticiones |
| **Servicio de cursos con IA** (otro equipo) | Registrar cursos y emitir insignias cuando el estudiante aprueba | Listo del lado de Talented; contrato en [docs/INTEGRACION_CURSOS.md](docs/INTEGRACION_CURSOS.md) y llave `SERVICIO_CURSOS_API_KEY` |

### LinkedIn

**Talented no obtiene vacantes de LinkedIn de forma automática.** Los términos de uso de LinkedIn prohíben extraer información de su sitio con programas (scraping), y su API de empleos solo está disponible para socios aprobados. Lo que sí se hace:

- Una vacante puede tener un enlace de LinkedIn para aplicar; la API lo marca con `es_linkedin: true`.
- Las empresas publican sus vacantes directamente en Talented.
- Las vacantes externas vienen de bolsas con API permitida (Adzuna y Jooble).

## Seguridad y privacidad

- **Autenticación:** la delega Neon Auth (OAuth con Google). La API no guarda contraseñas y valida cada token con llaves públicas.
- **Control de acceso:** cada ruta revisa el rol (estudiante, empresa o administrador). Las cuentas suspendidas reciben 403, y cada quien solo puede ver y modificar sus propios datos.
- **Aviso de privacidad:** para registrarse hay que aceptarlo, y se guarda la versión aceptada.
- **Visibilidad del perfil:** el estudiante decide qué secciones ven las empresas. La fecha de nacimiento nunca se muestra, y el correo solo si el estudiante activa «contacto» (apagado por defecto); sin eso, las empresas tampoco pueden invitarlo.
- **Archivos:** los PDF se validan por su contenido (no solo por la extensión) y se guardan con nombres generados, nunca con el nombre que trae el archivo. Los logos se vuelven a generar en el servidor (256×256, WebP): se eliminan los metadatos, como la ubicación GPS, y cualquier contenido escondido en la imagen. Los estudiantes no tienen foto de perfil a propósito, para evitar discriminación por apariencia en los procesos de selección.
- **Auditoría:** las acciones importantes quedan en `auditoria.eventos_auditoria`. Esa tabla solo admite inserciones: un trigger impide editar o borrar registros.
- **Secretos:** se leen del `.env`, que no se sube al repositorio.

## Limitaciones conocidas

- **Extracción del CV:** funciona con reglas (encabezados, fechas y el catálogo), no con IA. Un PDF escaneado no se puede leer, y un CV a dos columnas puede salir desordenado. Por eso todo lo extraído queda marcado como `extraido_cv` para que el estudiante lo revise.
- **Coincidencias:** se calculan con reglas transparentes, no con embeddings. Las vacantes importadas solo tienen las habilidades que se detectan en su texto, así que su porcentaje es menos preciso.
- **Vacantes importadas:** se importan a mano o desde la consola (todavía no hay tarea programada). El tipo, la modalidad y las habilidades se deducen del texto y pueden fallar en anuncios poco claros.
- **Big Five:** es una herramienta de orientación, no un diagnóstico (RF-34). La traducción al español es propia y no está validada en población mexicana. El puntaje 0–100 es el porcentaje de la escala, no un percentil, porque no hay normas de referencia. Los niveles bajo, medio y alto usan cortes fijos (40 y 60). El consentimiento del tutor se registra con el nombre que captura el estudiante, sin verificar su identidad. Las empresas ven solo el nivel de cada rasgo, y solo si el estudiante compartió su evaluación.
- **Postulaciones e invitaciones:** Talented registra que el estudiante se postuló, pero la solicitud se completa en el enlace de la vacante. Las invitaciones se ven dentro de Talented: todavía no se envían correos ni notificaciones.
- **Archivos:** en local se guardan en un volumen de Docker (`talented-almacen`), no en un almacenamiento en la nube.
- **Base local:** el Docker de este repositorio es solo para pruebas; los datos reales viven en Neon.

## Próximos cambios

| Bloque | Qué incluye |
| --- | --- |
| **Cierre** | Pruebas automáticas, revisión automática en GitHub y despliegue |
| **Después del MVP** | Importación programada de vacantes; almacenamiento de archivos en la nube; extracción del CV y coincidencias con IA (embeddings con `pgvector`); verificación de reseñas |

## Convención de commits

[Conventional Commits](https://www.conventionalcommits.org/es/) con emoji, por ejemplo `feat(vacantes)🔎: se agregó el listado de vacantes con filtros y el detalle`.

Cada commit, con lo que hace y cómo probarlo, está registrado en [docs/COMMITS.md](docs/COMMITS.md).
