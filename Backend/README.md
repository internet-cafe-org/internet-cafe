# Internet Café — API

API REST del Internet Café, implementada con FastAPI, SQLAlchemy async y PostgreSQL. Las rutas
de autenticación, perfil, equipos, escaneo y administración usan el prefijo `/api/v1`.
Los errores usan RFC 9457 (`application/problem+json`) vía `app/error_handlers.py` y omiten
`input`, credenciales, tokens y trazas en las respuestas.

- [Contrato de la API v0.2.1](contrato.md) y [especificación OpenAPI](openapi.yaml).
- [Configuración de PostgreSQL en Neon y roles de despliegue](db/README.md).

## Ejecutar la API en local

Necesitas Python 3.12, PostgreSQL local en ejecución y `psql` en el `PATH`. Desde la raíz del
repositorio, entra en `Backend/` y prepara el entorno virtual.

En Windows (PowerShell)

```powershell
cd Backend
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

En Linux o macOS

```bash
cd Backend
python3.12 -m venv .venv
source .venv/bin/activate
test -f .env || cp .env.example .env
```

1. Instala las dependencias. Si aún no tienes llaves para la base local, genera un juego con
   el segundo comando.

   ```sh
   python -m pip install -r requirements.txt
   python -m tools.generate_keys
   ```

   En `.env`, conserva las rutas `JWT_PRIVATE_KEY` y `JWT_PUBLIC_KEY` de la plantilla si
   generaste las llaves en `tools/keys/`. Reemplaza `DATA_ENC_KEYS` y agrega `BLIND_INDEX_KEY`
   con los valores de `tools/keys/keys.env`. Si reutilizas una base con datos cifrados, conserva
   sus llaves existentes. Mantén `.env` y `tools/keys/` fuera de Git.

2. Crea la base de desarrollo una sola vez. `psql` te pedirá la contraseña del usuario local
   `postgres`. Ajusta `DATABASE_URL` en `.env` al usuario, contraseña, puerto y base de tu
   instalación. Si la contraseña contiene caracteres reservados de URL, codifícalos en la URL.
   Conserva `APP_ENV=dev` y usa solo la conexión local para este procedimiento.

   ```sh
   psql -h localhost -p 5432 -U postgres -d postgres -W -c 'CREATE DATABASE internet_cafe_dev;'
   ```

3. Aplica las migraciones y arranca la API desde `Backend/`.

   ```sh
   python -m alembic upgrade head
   python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
   ```

4. Abre [Swagger UI](http://localhost:8000/docs) o [ReDoc](http://localhost:8000/redoc) (publicados directamente desde el contrato `openapi.yaml`). Comprueba que ambas rutas respondan con HTTP `200`.

   | Ruta | Respuesta esperada |
   |---|---|
   | [`GET /healthz`](http://localhost:8000/healthz) | `{"status":"ok","service":"backend"}` |
   | [`GET /readyz`](http://localhost:8000/readyz) | `{"status":"ready","database":"connected"}` |

## Documentación de la API desde el contrato (BE-17)

La API publica la documentación interactiva directamente desde `openapi.yaml` (con ejemplos de peticiones, respuestas y errores RFC 9457) sin modificar `/openapi.json` (usado para la validación interna de esquemas):

- Swagger UI desde el contrato: `GET /docs`
- ReDoc desde el contrato: `GET /redoc`
- Contrato publicado: `GET /contrato/openapi.json` y `GET /contrato/openapi.yaml`
- Documentación estática sin levantar el servidor: [`docs/api/index.html`](../docs/api/index.html)

> **Solo en `dev` y `test`.** Con `APP_ENV=prod` (o cualquier otro entorno) `/docs`, `/redoc`, `/contrato/openapi.*` y `/openapi.json` responden 404, igual que una ruta que no existe, para no publicar el mapa de la API en producción. Para consultar el contrato de producción usa el archivo estático o el entorno dev.

Si editas `openapi.yaml`, actualiza `contrato.md` y regenera la versión estática desde `Backend/`:

```bash
python -m tools.generar_docs_api
```

Para ejecutar las pruebas desde `Backend/`, instala las dependencias con
`python -m pip install -r requirements-dev.txt` y ejecuta `python -m pytest`. Para las pruebas
de integración con PostgreSQL, define `TEST_DATABASE_URL` en el entorno con una base separada
cuyo nombre contenga `test`, como `internet_cafe_test`.

## Correo transaccional (ST-BE-01)

`app.services.outbox.encolar_correo` agrega la fila cifrada a la sesión del evento. El llamador confirma
esa misma transacción. La autenticación usa este encolador para la verificación, la recuperación
y el aviso de cambio de contraseña. Las plantillas de OTP reciben `codigo` y `vence_en` con zona horaria.

El trabajador arranca con la API cuando están configurados `RESEND_API_KEY`, `EMAIL_FROM` y
`DATA_ENC_KEYS`. Configura un remitente del dominio verificado y una llave de Resend de solo envío
en el entorno. La prueba de integración usa PostgreSQL de pruebas y un transporte HTTP simulado.

El trabajador conserva el UUID del correo como clave de idempotencia. Reintenta fallos transitorios
después de 1, 5, 30 y 30 minutos, hasta cinco intentos. Vuelve a reclamar envíos interrumpidos al
vencer su reserva y descarta los OTP vencidos. Elimina el contenido cifrado al finalizar la entrega
o agotar los reintentos. Los reintentos se limitan a la ventana de idempotencia de Resend de 24 horas.

## Concurrencia (BE-05 / BE-07b)
Orden de bloqueos fijo: fila del equipo `FOR UPDATE` → retos → sesiones. Las cancelaciones de retos son `UPDATE` masivos con
`WHERE status = 'pending'`, así un reto `approved` nunca se pisa.

## Administración de cuentas por CLI (BE-20)
Desde `Backend/`, con `DATABASE_URL` y `BLIND_INDEX_KEY` (la misma de la API) en el entorno:

```bash
ADMIN_PASSWORD=... python -m tools.admin_cli create-admin --email admin@dominio --nombre "Nombre Apellido"
python -m tools.admin_cli block-user --email estudiante@dominio
```

- `create-admin` crea el administrador inicial. La contraseña solo se lee de `ADMIN_PASSWORD` (10 a 128 caracteres).
- `block-user` cumple RN-12: deja la cuenta en `blocked`, revoca todos sus refresh tokens y cierra su acceso activo con
  `admin_forced` (el PC se entera en su próximo latido). Se puede repetir sin error.
- El correo puede ir en `ADMIN_CLI_EMAIL` en lugar de `--email`. La salida solo muestra ids, nunca el correo ni la contraseña.
- Salida: `0` bien, `1` error de datos (cuenta inexistente o repetida, contraseña corta), `2` falta configuración.
- En GitHub la ejecuta el workflow `admin-cli` (QA-18).

## Preparación de la carga de dev (BE-19a)

Desde `Backend/` en PowerShell, con Python 3.12 y `DATABASE_URL` del proyecto Neon **dev**
(rol `svc_app`) cargada por el gestor de secretos. La base debe estar migrada.

```powershell
py -3.12 -m venv .venv
$python = '.\.venv\Scripts\python.exe'
& $python -m pip install -r tools/carga/requirements.txt
$env:APP_ENV = 'dev'
$env:SECRET_KEY = 'no-se-usa-en-la-semilla'
& $python -m tools.carga.datos
```

La semilla crea 300 equipos activos en `Sala Dev Locust` y guarda sus claves públicas en dev.
Conserva el archivo privado `.env.locust.json` para repetir la preparación y ejecutar Locust
desde este directorio. Git ya ignora el archivo. Al repetir con las mismas claves, la semilla
reutiliza los equipos existentes y aborta si encuentra un conflicto.

Para BE-19b, configura `RATE_LIMIT_ENABLED=false` temporalmente en el servicio **dev** de Render
(exactamente `false`, sin comillas ni espacios: con otro valor la API no arranca y Render sigue
sirviendo la versión anterior con el límite encendido) y comprueba que el despliegue esté activo.
Desde SEC-14 la API solo acepta equipos con firma. Usa el mismo origen
que `PUBLIC_API_BASE_URL` y un reloj sincronizado. Ejemplo desde la misma terminal:

```powershell
& $python -m locust -f tools/carga/locustfile.py --headless `
  --host https://internet-cafe-tq03.onrender.com -u 300 -r 10 -t 5m `
  --stop-timeout 35 --csv "$env:TEMP\locust-dev"
```

Cada usuario usa una identidad distinta, envía un latido inicial y luego uno cada 60 segundos.
En paralelo hace long-poll de 25 segundos. Locust registra las dos rutas por separado. Al terminar
la prueba, restablece `RATE_LIMIT_ENABLED=true` en dev y confirma el despliegue.

Los resultados del 27/11 están en `docs/qa/reporte-carga-dev.md`. Los 300 equipos
`DEV-LOCUST-*` quedan en dev para repetir la prueba; se retiran con el workflow `dev-reset`.
