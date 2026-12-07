# Talented · Backend

API de **Talented**, la plataforma que conecta a estudiantes y recién egresados del TecNM con vacantes y residencias profesionales, les dice qué les falta para calificar (el *gap*) y les ayuda a cerrarlo.

> Estado: **en desarrollo (MVP)**. Este README se actualiza en cada commit.

## Stack

| Pieza | Tecnología |
| --- | --- |
| API | Python 3.12 · FastAPI |
| Base de datos | PostgreSQL 18 + pgvector (Neon en producción, Docker en local) |
| Migraciones | SQLAlchemy 2 + Alembic |
| Autenticación | Neon Auth (Google y correo), validación de JWT en la API |
| Trabajos en segundo plano | Redis + cola de tareas |
| Contenedores | Docker Compose |

## Cómo levantarlo en local

Requisitos: Docker Desktop.

```bash
cp .env.example .env          # en PowerShell: copy .env.example .env
docker compose up -d db       # levanta Postgres 18 con pgvector
docker compose ps             # el servicio db debe decir "healthy"
docker compose up -d --build api   # levanta la API en http://localhost:8000
```

### Migraciones

```bash
docker compose exec api alembic upgrade head     # aplica todas las migraciones
docker compose exec api alembic current          # muestra la versión aplicada
```

> En **Neon** el esquema 0001 ya existe (se aplicó antes de usar Alembic). Ahí no se corre `upgrade` de la 0001: se marca como aplicada con `alembic stamp 0001`.

### Autenticación en local

La API valida el JWT de Neon Auth con `AUTH_JWKS_URL`. Para probar sin frontend, con `AUTH_MODO_DEV=true` existe `POST /auth/dev/token`, que emite un token de prueba firmado localmente (el mismo correo siempre genera el mismo usuario). En producción `AUTH_MODO_DEV` debe ser `false`.

- Salud de la API y la base: <http://localhost:8000/salud>
- Documentación interactiva (Swagger): <http://localhost:8000/docs>

Conexión: `postgresql://talented:talented_local@localhost:5432/talented`

## Plan del MVP

| Fase | Alcance |
| --- | --- |
| 0. Base | Estructura del proyecto, base de datos en Docker, API con `/salud`, migraciones |
| 1. Identidad | Validación del token de Neon Auth, registro como estudiante o empresa, aviso de privacidad |
| 2. Perfil y CV | Perfil, estudios, experiencia, habilidades e idiomas; casillas de visibilidad; extracción de datos de un CV en PDF |
| 3. Vacantes | Catálogo de habilidades, vacantes con filtros (ubicación, modalidad, tipo), detalle, porcentaje de coincidencia y gaps; publicación de vacantes por empresas; importación desde fuentes permitidas |
| 4. Insignias y CV | Registro de insignias emitidas por el servicio externo de cursos; CV adaptado en PDF |
| 5. Empresas | Lista de empresas, reseñas y reportes |
| 6. Autoconocimiento | Evaluación Big Five (apertura, responsabilidad, extraversión, amabilidad, estabilidad emocional) |
| 7. Administración | Panel de métricas, revisión de vacantes, usuarios y empresas, moderación de reseñas, cursos y auditoría |

## Registro de commits

Convención: [Conventional Commits](https://www.conventionalcommits.org/es/) con emoji, por ejemplo `feat(db)🐘: se agregó ...`.

| # | Commit | Qué se hizo | Cómo probarlo |
| --- | --- | --- | --- |
| 1 | `chore(repo)🎉` | Estructura inicial: README, `.gitignore`, `.gitattributes` y `.env.example` | Revisar que el repositorio tenga estos archivos |
| 2 | `feat(db)🐘` | Postgres 18 con pgvector en Docker; activa `citext` y `vector` al crear la base | `docker compose up -d db` y consultar `pg_extension` |
| 3 | `feat(api)🚀` | API base en FastAPI con `GET /salud`, configuración por `.env`, conexión con SQLAlchemy y Dockerfile | Abrir `/salud` y `/docs` |
| 4 | `feat(db)🗃️` | Alembic configurado y migración 0001 con el esquema inicial (20 tablas en 7 esquemas, enums, índices y triggers) | `alembic upgrade head` y contar tablas |
| 5 | `feat(db)🏢` | Migración 0002: nombre, proveedor de registro y último acceso en usuarios; estado de empresas; `empresa_miembros`; vacantes pausables con descripción y autor | `alembic upgrade head` y revisar columnas |
| 6 | `feat(db)🏅` | Migración 0003: esquema `aprendizaje` (cursos externos e insignias con código de verificación) y esquema `cv` (CV adaptados) | `alembic upgrade head` y revisar los esquemas nuevos |
| 7 | `feat(db)⭐` | Migración 0004: esquema `reputacion` con reseñas por categoría (1 a 5), una por usuario y empresa, y reportes con flujo de moderación | `alembic upgrade head` |
| 8 | `feat(db)🧠` | Migración 0005: esquema `autoconocimiento` con evaluaciones Big Five (5 rasgos de 0 a 100), privadas por defecto | `alembic upgrade head` y `alembic current` = `0005` |
| 9 | `feat(auth)🔐` | Validación de JWT de Neon Auth (JWKS, EdDSA/ES256/RS256), tokens de prueba en modo desarrollo y `GET /yo` | Pedir token en `/auth/dev/token` y llamar `/yo` desde `/docs` |
| 10 | `feat(auth)📝` | `POST /registro`: alta como estudiante o empresa con aviso de privacidad aceptado (versión guardada), perfil o empresa inicial y evento de auditoría | Registrarse desde `/docs` con un token de prueba y ver `registrado: true` en `/yo` |
| 11 | `feat(auth)🛡️` | Dependencias `obtener_cuenta` (exige registro, bloquea cuentas suspendidas, actualiza último acceso) y `requerir_rol`; `GET /cuenta` | Llamar `/cuenta` antes y después de registrarse; suspender la cuenta con SQL y ver el 403 |
| 12 | `fix(auth)🐛` | `POST /registro` rechaza con 422 un registro que mande el bloque `estudiante` y el bloque `empresa` juntos | Enviar el ejemplo completo de `/docs` y ver el 422 |
| 13 | `feat(perfil)👤` | `GET /perfil`, `PATCH /perfil` (resumen y datos académicos) y `PUT /perfil/visibilidad` (casillas de lo que ven las empresas), con auditoría | Con un estudiante registrado: leer, editar y cambiar casillas desde `/docs` |
| 14 | `feat(perfil)🎓` | Alta, edición (reemplazo completo) y borrado de estudios y experiencias del perfil; valida fechas y solo deja tocar lo propio | `POST/PUT/DELETE /perfil/estudios` y `/perfil/experiencias` desde `/docs` y revisar `GET /perfil` |
| 15 | `feat(catalogo)📚` | Migración 0006 con 62 habilidades base (técnicas, herramientas, blandas e idiomas) y 65 alias; `GET /habilidades?q=` busca sin importar acentos ni mayúsculas | `docker compose exec api alembic upgrade head` y buscar `js`, `english` o `scrum` en `/docs` |
| 16 | `feat(perfil)🧩` | `PUT/DELETE /perfil/habilidades/{id}`: habilidades del catálogo en el perfil; idiomas con nivel MCER obligatorio (1=A1 … 6=C2) y demás con nivel opcional (1=básico … 5=experto) | Buscar el id en `/habilidades` y asignarlo; ver `nivel_texto` en `GET /perfil` |
| 17 | `feat(cv)📤` | `POST /perfil/cv` sube el CV en PDF (máx. 5 MB, se revisa la firma del archivo), historial con el actual marcado, descarga y borrado; se guarda en el volumen `talented-almacen` | `docker compose up -d` (crea el volumen) y subir un PDF desde `/docs` |
| 18 | `feat(cv)🔍` | `POST /perfil/cv/procesar` lee el texto del PDF, ubica secciones y detecta habilidades e idiomas del catálogo (nivel MCER por A1–C2, palabras o TOEFL); queda como tarea en `ia.tareas` | `docker compose up -d --build` (instala pypdf), subir un CV y procesarlo |
| 19 | `feat(cv)🗂️` | La extracción también arma estudios (institución, título, nivel, fechas) y experiencias (organización, puesto, tipo, descripción); no duplica lo capturado a mano y al reprocesar reemplaza solo lo extraído | Procesar el CV dos veces y revisar que no se dupliquen en `GET /perfil` |
| 20 | `feat(vacantes)🏢` | Migración 0007 (fuentes Talented, Adzuna y Jooble; nombre normalizado de empresas). Las empresas publican, editan, pausan, reanudan y retiran sus vacantes con habilidades requeridas (`/empresa/vacantes`); vencen a los 60 días si no se indica fecha | `alembic upgrade head` y, con el token de la empresa, publicar una vacante desde `/docs` |
| 21 | `feat(vacantes)🔎` | `GET /vacantes` con búsqueda de texto, ubicación (estado y ciudad sin importar acentos), modalidad, tipo (residencia, prácticas, primer empleo), carrera, habilidad y paginación; `GET /vacantes/{id}` con descripción, empresa, habilidades y enlace (marca si es de LinkedIn). Solo muestra vigentes de empresas activas | Con el token de Ana, listar y filtrar desde `/docs` |
| 22 | `feat(vacantes)📥` | Importador de Adzuna (México): clasifica tipo y modalidad, descarta puestos senior o de jefatura, ubica estado y ciudad, detecta habilidades del catálogo, reutiliza empresas por nombre y marca vencidas a los 30 días. `POST /admin/importaciones/adzuna` (solo administrador) o `python -m app.modulos.vacantes.importadores adzuna` | Poner `ADZUNA_APP_ID` y `ADZUNA_APP_KEY` en `.env`, hacer administrador a una cuenta e importar |
| 23 | `feat(vacantes)🌐` | Importador de Jooble con la misma clasificación; `POST /admin/importaciones/jooble` | Poner `JOOBLE_API_KEY` en `.env` e importar |
| 24 | `feat(matching)🎯` | `GET /vacantes/{id}/coincidencia`: porcentaje (reglas-v1: 85 % habilidades ponderadas por peso, obligatoriedad y nivel + 15 % carrera), habilidades cumplidas y brechas (falta, nivel insuficiente, nivel sin confirmar) guardadas en `matching`; se recalcula solo si cambió el perfil o la vacante. `PATCH /coincidencias/brechas/{id}` marca una brecha como incorrecta | Con Ana, ver la coincidencia de una vacante, bajar el nivel de una habilidad y volver a consultarla |
| 25 | `feat(matching)⭐` | Para estudiantes, `GET /vacantes` trae el % de `coincidencia` de cada vacante, permite `ordenar=coincidencia` y `minimo_coincidencia`; `GET /coincidencias/recomendadas` devuelve las vacantes con mayor coincidencia | Con Ana, listar ordenando por coincidencia y pedir recomendadas |

## Limitaciones conocidas

- **Cursos con IA:** la generación de cursos la desarrolla otro equipo. Este backend solo recibe las insignias que ese servicio emite.
- **Vacantes externas:** no se extraen vacantes de LinkedIn (sus términos de uso lo prohíben). Se importarán solo de fuentes con API permitida y las empresas podrán publicar directamente.
- **Reseñas:** en el MVP no se verifica que quien reseña haya tenido un proceso real con la empresa (RF-25); las reseñas se marcan como no verificadas.
- **Big Five:** es una herramienta de orientación, no un diagnóstico ni una evaluación psicométrica validada (RF-34).
- **Extracción del CV:** se hace con reglas (encabezados, fechas y catálogo), sin modelo de IA. Funciona con CVs de texto en formato común; un PDF escaneado (imagen) no se puede leer y CVs con diseños de varias columnas pueden salir desordenados. Por eso todo lo extraído queda marcado como `extraido_cv` para que el estudiante lo revise.
- **Vacantes importadas:** Adzuna y Jooble se consultan bajo demanda (no hay tarea programada todavía). Jooble solo entrega un fragmento de la descripción y su llave gratuita tiene un límite de peticiones. El tipo (residencia, prácticas, primer empleo), la modalidad y las habilidades se deducen del texto, así que pueden fallar en anuncios poco claros.
- **Coincidencias:** el porcentaje se calcula con reglas transparentes (habilidades, niveles y carrera), no con embeddings ni IA. Las vacantes importadas solo tienen las habilidades que se detectan en su texto, así que su porcentaje es menos preciso que el de las publicadas por empresas.
- **Base de datos local:** el Docker de este repositorio es solo para pruebas; los datos reales viven en Neon.
