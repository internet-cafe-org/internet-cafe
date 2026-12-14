# Contrato de Backend y Especificación de Datos / OpenAPI v0.2.1 - Sprint 2

> Fuente de verdad: el bloque YAML de este documento es idéntico a `openapi.yaml`.
> Estado: **borrador para aprobación** de los líderes de UI, Desktop y Seguridad.

## 1. Objetivo del Módulo
Contrato técnico y de datos de la API REST del sistema Internet Café, acordado con los equipos de UI, Desktop y Seguridad.

| Entrega | Contenido |
|---|---|
| **v0.2 · lunes 02/11** | Latido del equipo con `mode` y estado de sesión; sesión actual del equipo; cierres (`user_logout_pc`, `machine_shutdown`, y el aviso de cierres remotos por latido). |
| **v0.2 · martes 03/11** | `/me` (perfil, historial, sesión activa, cierre propio); administración (salas, equipos, sesiones y cierre forzado); firma por petición del equipo. |
| **v0.2.1 · sábado 14/11** | `/auth/*` y `/machine/enroll` según el SRS §10.3; autenticación de `/scan/*` y `/machine/challenges`; retiro de las rutas de v0.1 que nunca existieron en la API. |

## 2. Cambios

### SEC-14 · credencial provisional retirada
- **Retirado** el esquema `machineProvisional` (`X-Machine-Key`): `/machine/*`, excepto enroll, solo acepta `machineSignature`. Un token sin firma responde 401 `MACHINE_SIGNATURE_INVALID`.
- **Retirado** `provisional_credential` de la respuesta de `POST /machine/enroll`. **Cambio incompatible:** el escritorio anterior a SEC-14 no puede enrolarse; primero hay que actualizarlo.
- **Retiradas** las variables `MACHINE_AUTH_MODE` y `RETOS_ACEPTAN_SOLO_CODIGO`.

### v0.2.1 respecto a v0.2
- **Nuevo** `POST /auth/register` y `POST /auth/login` (SEC-02).
- **Documentados** `POST /auth/refresh` y `POST /auth/logout` (SEC-03a), que ya existían en la API pero no estaban en el YAML.
- **Nuevo** `POST /machine/enroll` (SEC-05), con la forma del SRS §8.4 y §12.4.
- **Documentados** `GET /healthz` y `GET /readyz`, fuera del prefijo `/api/v1`.
- **Cambia** `/scan/preview` y `/scan/claim`: exigen `bearerAuth`. El usuario sale del access token; se elimina la cabecera `X-User-Id`.
- **Cambia** `/machine/challenges` y `/machine/challenges/wait`: usan la misma autenticación que el resto de `/machine/*` (hoy solo `machineSignature`, ver SEC-14); ya no basta con `X-Machine-Code`.
- **Cambia** la cookie de refresh: se llama `__Secure-rt` (SRS §12.2); antes era `refresh_token`.
- **Nuevas** respuestas `Locked` (423), `TooManyRequests` (429) y `ServiceUnavailable` (503), y los esquemas `AccessToken`, `SessionUser`, `LoginResponse` y `MachineJwk`.
- **Retiradas** `/registro`, `/enroll`, `/credencial-provisional` y `/long-poll`: venían del borrador v0.1 y la API nunca las implementó. Sus reemplazos son `/auth/register`, `/machine/enroll`, la firma del equipo y `/machine/challenges/wait`.

### BE-13 (Sprint 3)
- **Nuevo** `POST /admin/machines/{id}/enrollment-code` (201) y `POST /admin/machines/{id}/revoke-key` (200).
- **Cambia** `PATCH /admin/machines/{id}`: activar un equipo deshabilitado sin clave lo deja en `pending_enrollment` (antes 409).

### ST-SEC-01 (Sprint 4)
- **Nuevo** `POST /auth/verify-email` (204), `POST /auth/resend-code` (202), `POST /auth/password/forgot` (202) y `POST /auth/password/reset` (204).
- **Nuevos** códigos de error `OTP_INVALID` (400), `OTP_ALREADY_USED` (409), `OTP_EXPIRED` (410) y `OTP_MAX_ATTEMPTS` (429).
- **Nuevo** `POST /admin/machines/{id}/enrollment-code` (201) y `POST /admin/machines/{id}/revoke-key` (200).
- **Cambia** `PATCH /admin/machines/{id}`: activar un equipo deshabilitado sin clave lo deja en `pending_enrollment` (antes 409).

### ST-BE-02 (Sprint 4)
- **Nuevo** `GET /admin/users`: lista paginada con búsqueda exacta por correo o código (índice ciego).
- **Nuevo** `PATCH /admin/users/{id}`: edita `role` y `status`. Bloquear revoca los refresh tokens y cierra la sesión abierta con `admin_forced`, igual que `admin_cli block-user`.
- **Nuevos** esquemas `AdminUser`, `AdminUsersPage` y `UserPatch`.

### BE-17 (Sprint 5)
- **Añadidos** `servers`, `tags` y ejemplos (peticiones, respuestas exitosas y errores RFC 9457) en la especificación OpenAPI.
- **Nuevas** rutas de documentación desde el contrato (`openapi.yaml`): `GET /contrato/openapi.json`, `GET /contrato/openapi.yaml`, `GET /docs` (Swagger UI) y `GET /redoc` (ReDoc), además de la documentación estática en `docs/api/index.html`.

### Códigos OTP sin enumeración (Sprint 5)
- **Cambia** `POST /auth/verify-email` y `POST /auth/password/reset`: `OTP_ALREADY_USED` (409) y `OTP_EXPIRED` solo se responden si el código enviado es el correcto; con cualquier otro código responden `OTP_INVALID` (400), igual que un correo inexistente. Así no se revela qué cuentas existen o ya están verificadas. El esquema no cambia.
- **Corrige** el `code` de 6 dígitos: la API ya solo acepta dígitos ASCII `0-9`, como dice el patrón del contrato (`\d` en JSON Schema es ASCII); antes aceptaba dígitos de otros alfabetos.

### Cuentas no activas (Sprint 5)
- **Cambia** la autorización con access token: cada petición lee `status` y `role` de la base. Una cuenta bloqueada o sin verificar responde **403 `FORBIDDEN`** aunque su token siga vigente, y quitarle el rol de admin corta `/admin/*` de inmediato (RN-09, RN-12, RF-ADM-08).
- **Añadido** `403` a `POST /scan/preview`, `GET /me/sessions`, `GET /me/sessions/active` y `POST /me/sessions/{id}/end`, que ya lo podían devolver por esta regla.

### Corrección de nulos (Sprint 5)
- **Corrige** `nullable` junto a `$ref`, que OpenAPI 3.0 ignora: `session` de `GET /me/sessions/active` y `end_reason` de `MySession` y `AdminSession` pasan a esquemas en línea con `nullable: true` (los mismos campos que `MySession` y los valores de `SessionEndReason` más `null`, como pide OpenAPI 3.0.3; una prueba unitaria lo comprueba). La API no cambia; ahora la especificación acepta el `null` que ya devolvía.

### v0.2 respecto a v0.1
- **Nuevo** `POST /machine/heartbeat`, `GET /machine/sessions/current`, `POST /machine/sessions/current/end`.
- **Nuevo** `GET /me`, `GET /me/sessions`, `GET /me/sessions/active`, `POST /me/sessions/{id}/end`.
- **Nuevo** `GET|POST /admin/labs`, `GET /admin/machines`, `PATCH /admin/machines/{id}`, `GET /admin/sessions`, `POST /admin/sessions/{id}/end`.
- **Nuevo** código de error genérico `CONFLICT` (409). Los demás vienen del catálogo del SRS §10.5.
- `ProblemDetails` pasa a llamarse `ProblemDetail` y es el único esquema de error (antes convivían los dos nombres); se añade `FieldError`.

### Impacto en los clientes
- **UI:** regenerar `frontend/src/api/schema.d.ts`; `services/auth.ts` ya usa la forma de `/auth/register` y `/auth/login`. La cookie cambia de nombre, pero la web no la lee (es HttpOnly).
- **Desktop:** `EnrollmentRequest` pasa a `{enrollment_code, jwk, proof, hostname?, app_version?}` y `EnrollmentResponse` a `{machine_id, code, lab, mode, keyid}`, en `POST /machine/enroll`. Las demás rutas `/machine/*` van firmadas.

## 3. Autenticación por actor
| Esquema | Rutas | Detalle |
|---|---|---|
| Ninguno (público, con rate limit) | `/healthz`, `/readyz`, `/auth/register`, `/auth/verify-email`, `/auth/resend-code`, `/auth/login`, `/auth/password/*` | El rate limit llega con SEC-09 (`RATE_LIMIT_ENABLED`); `resend-code` y `password/forgot` limitan 3 envíos por hora. |
| Cookie `__Secure-rt` + `Origin` | `/auth/refresh`, `/auth/logout` | Ver la sección 4. |
| `bearerAuth` | `/me/*`, `/scan/*`, `/admin/*` | Access token ES256 de 10 min (`alg` fijo, `iss`, `aud = web`, `sub`, `role`, `jti`). `/admin/*` exige `role = admin` (`FORBIDDEN` si no). |
| Código de un solo uso + prueba de posesión | `/machine/enroll` | Ver la sección 5. |
| `machineSignature` | `/machine/*` excepto enroll | RFC 9421 con `@method`, `@target-uri` y `content-digest` (RFC 9530). `created` ±30 s (`MACHINE_CLOCK_SKEW`); nonce no repetido en 60 s; firma ausente, inválida o repetida → `MACHINE_SIGNATURE_INVALID`. |

La firma es la única autenticación del equipo (dependencia `require_machine`); no hay modo alternativo ni token (SEC-14).

Perfil de la firma (vectores en `contracts/test-vectors`, SEC-08): `sig1`, `ecdsa-p256-sha256` (o `rsa-v1_5-sha256` si el equipo enroló la clave RSA del TPM, ST-SEC-04; el `alg` debe ser el del tipo de la clave), componentes `@method`, `@target-uri` y, solo con cuerpo, `content-digest`; parámetros `created`, `keyid` (huella RFC 7638), `alg` y `nonce`; `@target-uri` = `PUBLIC_API_BASE_URL` + ruta + query; firma `r||s` de 64 bytes en base64 (con RSA, la firma RSASSA-PKCS1-v1_5 del largo del módulo).

## 4. Sesión web: registro, login, refresh y logout
- **Registro** (`POST /auth/register`): con datos válidos responde siempre 202 con el cuerpo vacío, también si el correo o el código estudiantil ya existen (no se crea otra cuenta ni se revela cuál existe). Contraseña de 10 a 128 caracteres (Argon2id); `privacy_consent` debe ser `true`; un dominio de correo no permitido devuelve 422. En el MVP la cuenta queda activa (`REQUIRE_EMAIL_VERIFICATION=false`, backlog §4) y la web inicia sesión sola.
- **Login** (`POST /auth/login`): devuelve `{access_token, token_type: "Bearer", expires_in, user: {id, full_name, role}}` y pone la cookie. Credenciales inválidas o cuenta bloqueada → 401 `AUTH_INVALID_CREDENTIALS`, sin distinguir si el correo existe.
- **Cookie:** `__Secure-rt`, HttpOnly, Secure, SameSite=Strict, `Path=/api/v1/auth`, 7 días. El refresh es opaco (256 bits), la API guarda solo su hash y nunca viaja en el cuerpo. El access token se entrega en el cuerpo y el cliente lo guarda en memoria.

| Método y ruta | Descripción | Respuestas |
|---|---|---|
| `POST /api/v1/auth/refresh` | Rota el refresh (revoca el usado y emite otro en la misma familia) y devuelve `{access_token, token_type, expires_in}` | 200; 401 `AUTH_INVALID_CREDENTIALS` (sin cookie, desconocido, revocado o reutilizado); 401 `AUTH_TOKEN_EXPIRED` (vencido); 403 `FORBIDDEN` (`Origin` no permitido) |
| `POST /api/v1/auth/logout` | Revoca la familia del token y borra la cookie. Idempotente | 204; 403 `FORBIDDEN` (`Origin` no permitido) |
| `POST /api/v1/auth/verify-email` | Valida el OTP `verify_email` de 6 dígitos y activa la cuenta | 204; 400 `OTP_INVALID`; 409 `OTP_ALREADY_USED`; 410 `OTP_EXPIRED`; 429 `OTP_MAX_ATTEMPTS` / `RATE_LIMITED` |
| `POST /api/v1/auth/resend-code` | Invalida OTP previos, genera uno nuevo y encola el correo (máx. 3/hora) | 202; 422 `VALIDATION_ERROR`; 429 `RATE_LIMITED` |
| `POST /api/v1/auth/password/forgot` | Si la cuenta está activa, genera OTP `reset_password` y encola el correo | 202; 422 `VALIDATION_ERROR`; 429 `RATE_LIMITED` |
| `POST /api/v1/auth/password/reset` | Valida el OTP `reset_password`, actualiza contraseña, revoca sesiones y encola aviso | 204; 400 `OTP_INVALID`; 409 `OTP_ALREADY_USED`; 410 `OTP_EXPIRED`; 422 `VALIDATION_ERROR`; 429 `OTP_MAX_ATTEMPTS` / `RATE_LIMITED` |

Si se presenta un refresh token ya revocado **fuera de la gracia de 10 s** se considera robo y se revoca toda la familia. Dentro de la gracia (dos pestañas que renuevan a la vez) se emite otro token de la misma familia (SEC-03b). `Origin` se valida contra `FRONTEND_BASE_URL`, `ALLOWED_ORIGIN` y, solo en dev, `ORIGEN_PREVIEW_REGEX`.

**Bloqueo y límites (SEC-09):** 5 contraseñas fallidas seguidas bloquean la cuenta 15 min (423 `AUTH_ACCOUNT_LOCKED`). `/auth/*`, `/scan/claim` y `/machine/enroll` admiten 10 peticiones por minuto por cuenta y por IP (429 `RATE_LIMITED` con `Retry-After`); el refresh solo cuenta por su token.

## 5. Enrolamiento del equipo (`POST /machine/enroll`)
1. El administrador genera un código de un solo uso que vence en 24 h. Lo genera `POST /admin/machines/{id}/enrollment-code` (BE-13), que lo muestra una sola vez e invalida los anteriores sin usar; en dev también lo genera la semilla (QA-02a). `POST /admin/machines/{id}/revoke-key` borra la clave del equipo y exige enrolarlo de nuevo.
2. El equipo genera un par ECDSA P-256 y envía `{enrollment_code, jwk, proof}`. `jwk` es la clave pública (`kty = EC`, `crv = P-256`, `x`, `y`; sin `d`). `proof` es la firma ECDSA P-256 / SHA-256 de los bytes UTF-8 de `enrollment_code`, en formato `r||s` de 64 bytes y base64url sin relleno.
   - **Clave del TPM (ST-SEC-04, HU-28):** en Windows con TPM 2.0 el equipo puede enrolar en su lugar la clave RSA no exportable de `Windows-MY` (SunMSCAPI). `jwk` es `{kty: "RSA", n, e}` (2048, 3072 o 4096 bits, `e = AQAB`, sin parte privada ni ceros a la izquierda) y `proof` es la firma RSASSA-PKCS1-v1_5 / SHA-256 (`SHA256withRSA`) del código, en base64url sin relleno (342 caracteres con 2048 bits). La huella RFC 7638 usa `e`, `kty` y `n`. Después el equipo firma sus peticiones con `alg="rsa-v1_5-sha256"`. Sin TPM se sigue usando la clave P-256 del PKCS12.
3. La API valida el JWK, verifica la firma, calcula la huella RFC 7638 (`keyid`), marca el código como usado, pasa el equipo a `active` y audita `machine.enroll`. Todo en una transacción.
4. Respuesta 201: `{machine_id, code, lab, mode, keyid}`. No incluye ninguna credencial: desde aquí el equipo firma cada petición.

Errores: código inexistente, usado o vencido → 401 `ENROLLMENT_CODE_INVALID`; firma inválida → 401 `MACHINE_SIGNATURE_INVALID`; JWK inválido, o con miembros en base64url con relleno o no canónico → 422 `VALIDATION_ERROR`; clave ya registrada por otro equipo → 409 `CONFLICT`.

## 6. Latido y cierres
- `POST /machine/heartbeat` (cada 60 s): `{ "server_time", "mode", "session_status", "session_id?", "end_reason?" }`.
  `session_status`: `active` | `ended` | `none`. El equipo envía `session_id` con la sesión que cree tener; si ya cerró, recibe `ended` y el `end_reason`, que es como se entera de un cierre remoto (web, administrador o reemplazo).
- Motivos de cierre (`end_reason`): `user_logout_pc`, `user_logout_web`, `superseded`, `heartbeat_timeout`, `admin_forced`, `machine_shutdown`.
- Un cierre es atómico e idempotente: el primero gana y un reintento devuelve el estado final sin error.
- Sin latido durante 3 min la API cierra la sesión con `ended_at = last_heartbeat_at` (RN-07; tarea periódica).

## 7. Formato de errores (QA-03)
- Todos los errores salen como `application/problem+json` con el esquema `ProblemDetail`.
- `type` se arma con `ERRORS_BASE_URL` más el `code` en kebab-case (`CHALLENGE_EXPIRED` → `/challenge-expired`).
- Los 422 llevan `code: VALIDATION_ERROR` y `errors[]` con `field` y `message`. No devuelven `input` ni `ctx`, para no repetir contraseñas u otros datos del cliente. Los cuerpos de `/auth/*`, `/machine/enroll`, `/machine/heartbeat`, `/me` y `/admin` rechazan campos desconocidos.
- Además del catálogo del SRS §10.5 existen los códigos genéricos `BAD_REQUEST`, `NOT_FOUND`, `METHOD_NOT_ALLOWED`, `INTERNAL_ERROR` y `CONFLICT`.
- Un 500 no incluye la traza; el servidor registra un `request_id` que viaja en la cabecera `X-Request-ID`.
- Ninguna respuesta incluye contraseñas, hashes, refresh tokens, claves privadas ni el código de estudiante completo (siempre `student_code_masked`). La única excepción es el código de enrolamiento de un solo uso, que `POST /admin/machines/{id}/enrollment-code` (BE-13) muestra una sola vez, con `Cache-Control: no-store`; la API guarda solo su hash.

## 8. Especificación OpenAPI v0.2.1
```yaml
openapi: 3.0.3
info:
  title: Internet Cafe API - Contrato
  version: 0.2.1
  description: 'Contrato de datos y endpoints. v0.2.1: agrega /auth/* (registro, login, refresh y logout), /machine/enroll,
    /healthz y /readyz; /scan/* exige el access token y /machine/challenges usa la autenticación del equipo; se
    retiran las rutas de v0.1 que nunca existieron en la API (/registro, /enroll, /credencial-provisional y /long-poll).
    v0.2 (BE-18): latido con `mode`, sesión actual y cierres del equipo; /me; administración; firma por petición
    del equipo.'
servers:
- url: http://localhost:8000
  description: Desarrollo local
- url: https://internet-cafe-tq03.onrender.com
  description: Entorno dev (Render)
- url: https://internet-cafe-backend-prod.onrender.com
  description: Producción (Render)
tags:
- name: salud
  description: Liveness y readiness del servicio.
- name: auth
  description: Registro, inicio de sesión, renovación, cierre de sesión y OTP de verificación/recuperación.
- name: machine
  description: Enrolamiento del equipo, retos QR, latido y cierre de sesión desde el PC.
- name: scan
  description: Vista previa y confirmación del código QR desde el móvil del estudiante.
- name: me
  description: Perfil, cambio de contraseña, historial y cierre de sesión del usuario autenticado.
- name: admin
  description: Gestión administrativa de salas, equipos, códigos de enrolamiento, accesos, exportación CSV y usuarios.
paths:
  /healthz:
    get:
      tags:
      - salud
      security: []
      summary: Liveness
      description: Responde sin tocar la base de datos. Fuera del prefijo `/api/v1`.
      responses:
        '200':
          description: La API está viva.
          content:
            application/json:
              schema:
                type: object
                required:
                - status
                properties:
                  status:
                    type: string
                    example: ok
              examples:
                ok:
                  summary: Servicio activo
                  value:
                    status: ok
                    service: backend
  /readyz:
    get:
      tags:
      - salud
      security: []
      summary: Readiness
      description: Verifica la conexión a la base de datos. Fuera del prefijo `/api/v1`.
      responses:
        '200':
          description: La base de datos responde.
          content:
            application/json:
              schema:
                type: object
                required:
                - status
                properties:
                  status:
                    type: string
                    example: ready
              examples:
                ready:
                  summary: Base de datos disponible
                  value:
                    status: ready
                    database: connected
        '503':
          $ref: '#/components/responses/ServiceUnavailable'
  /api/v1/auth/register:
    post:
      tags:
      - auth
      security: []
      summary: Registro de estudiante (SEC-02)
      description: Crea la cuenta con los datos personales cifrados (interfaz `pii`) y la contraseña en Argon2id.
        Con datos válidos responde **siempre 202**, también si el correo o el código ya existen; en ese caso no
        crea otra cuenta ni revela cuál existe (RF-AUT-01). En el MVP la cuenta queda activa (`REQUIRE_EMAIL_VERIFICATION=false`,
        backlog §4) y la web inicia sesión sola con `/auth/login`.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              additionalProperties: false
              required:
              - email
              - student_code
              - full_name
              - password
              - privacy_consent
              properties:
                email:
                  type: string
                  format: email
                  maxLength: 254
                  description: Correo institucional. Un dominio no permitido (`ALLOWED_EMAIL_DOMAINS`) devuelve
                    422.
                  example: ana.perez@test.invalid
                student_code:
                  type: string
                  minLength: 4
                  maxLength: 20
                  pattern: ^[0-9A-Za-z-]+$
                  example: '2021123434'
                full_name:
                  type: string
                  minLength: 2
                  maxLength: 120
                  example: Ana Pérez
                password:
                  type: string
                  format: password
                  minLength: 10
                  maxLength: 128
                privacy_consent:
                  type: boolean
                  enum:
                  - true
                  description: Aceptación explícita del tratamiento de datos.
            examples:
              registro_estudiante:
                summary: Solicitud de registro válida
                value:
                  email: ana.perez@test.invalid
                  student_code: '2021123434'
                  full_name: Ana Pérez
                  password: ClaveEjemplo2026!
                  privacy_consent: true
      responses:
        '202':
          description: Solicitud aceptada. Cuerpo vacío; no revela si la cuenta ya existía.
        '422':
          $ref: '#/components/responses/ValidationError'
        '429':
          $ref: '#/components/responses/TooManyRequests'
  /api/v1/auth/login:
    post:
      tags:
      - auth
      security: []
      summary: Inicio de sesión (SEC-02)
      description: Emite el access token ES256 (10 min, `aud = web`) y pone la cookie de refresh `__Secure-rt`.
        Credenciales inválidas → 401 `AUTH_INVALID_CREDENTIALS` sin distinguir si el correo existe; cuenta bloqueada
        por el administrador → 401 `AUTH_INVALID_CREDENTIALS`; cuenta sin verificar (solo con `REQUIRE_EMAIL_VERIFICATION=true`)
        → 403 `AUTH_EMAIL_NOT_VERIFIED`.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              additionalProperties: false
              required:
              - email
              - password
              properties:
                email:
                  type: string
                  format: email
                  maxLength: 254
                password:
                  type: string
                  format: password
                  minLength: 1
                  maxLength: 128
            examples:
              login_estudiante:
                summary: Credenciales de estudiante
                value:
                  email: ana.perez@test.invalid
                  password: ClaveEjemplo2026!
      responses:
        '200':
          description: Sesión iniciada.
          headers:
            Set-Cookie:
              description: '`__Secure-rt=<refresh opaco>; HttpOnly; Secure; SameSite=Strict; Path=/api/v1/auth;
                Max-Age=604800`. El refresh nunca viaja en el cuerpo.'
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/LoginResponse'
              examples:
                sesion_iniciada:
                  summary: Access token y datos mínimos de sesión
                  value:
                    access_token: eyJhbGciOiJFUzI1NiJ9…
                    token_type: Bearer
                    expires_in: 600
                    user:
                      id: 7b2c1a90-4f3d-4c8a-9b1e-0a2b3c4d5e6f
                      full_name: Ana Pérez
                      role: student
        '401':
          $ref: '#/components/responses/Unauthorized'
        '403':
          $ref: '#/components/responses/Forbidden'
        '422':
          $ref: '#/components/responses/ValidationError'
        '423':
          $ref: '#/components/responses/Locked'
        '429':
          $ref: '#/components/responses/TooManyRequests'
  /api/v1/auth/refresh:
    post:
      tags:
      - auth
      security: []
      summary: Renovar el access token (SEC-03a)
      description: 'Rota el refresh de la cookie (revoca el usado y emite otro en la misma familia) y devuelve un
        access token nuevo. Sin cookie, desconocido, revocado o reutilizado → 401 `AUTH_INVALID_CREDENTIALS`; vencido
        → 401 `AUTH_TOKEN_EXPIRED`. Presentar un refresh ya revocado revoca toda la familia. Responde con `Cache-Control:
        no-store`.'
      parameters:
      - in: cookie
        name: __Secure-rt
        required: false
        description: Refresh token opaco de 256 bits; la API solo guarda su hash.
        schema:
          type: string
      - in: header
        name: Origin
        required: false
        description: Si viene, debe ser el origen permitido (`ALLOWED_ORIGIN`); si no, 403 `FORBIDDEN`.
        schema:
          type: string
        example: https://internet-cafe-dev.vercel.app
      responses:
        '200':
          description: Access token renovado.
          headers:
            Set-Cookie:
              description: '`__Secure-rt=<refresh opaco>; HttpOnly; Secure; SameSite=Strict; Path=/api/v1/auth;
                Max-Age=604800`. El refresh nunca viaja en el cuerpo.'
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/AccessToken'
              examples:
                token_renovado:
                  summary: Nuevo access token ES256
                  value:
                    access_token: eyJhbGciOiJFUzI1NiJ9…
                    token_type: Bearer
                    expires_in: 600
        '401':
          $ref: '#/components/responses/Unauthorized'
        '403':
          $ref: '#/components/responses/Forbidden'
  /api/v1/auth/logout:
    post:
      tags:
      - auth
      security: []
      summary: Cerrar la sesión web (SEC-03a)
      description: 'Revoca la familia del refresh de la cookie y la borra. Idempotente: responde 204 aunque no haya
        cookie.'
      parameters:
      - in: cookie
        name: __Secure-rt
        required: false
        description: Refresh token opaco de 256 bits; la API solo guarda su hash.
        schema:
          type: string
      - in: header
        name: Origin
        required: false
        description: Si viene, debe ser el origen permitido (`ALLOWED_ORIGIN`); si no, 403 `FORBIDDEN`.
        schema:
          type: string
        example: https://internet-cafe-dev.vercel.app
      responses:
        '204':
          description: Sesión cerrada.
          headers:
            Set-Cookie:
              description: Borra la cookie `__Secure-rt` (`Max-Age=0`).
              schema:
                type: string
        '403':
          $ref: '#/components/responses/Forbidden'
  /api/v1/auth/verify-email:
    post:
      tags:
      - auth
      security: []
      summary: Verificar correo con OTP (ST-SEC-01)
      description: Valida el código OTP de 6 dígitos (`verify_email`), marca el código como consumido y activa la
        cuenta del estudiante. Código inválido o inexistente → 400 `OTP_INVALID`; ya usado → 409 `OTP_ALREADY_USED`;
        expirado (>10 min) → 410 `OTP_EXPIRED`; superó 5 intentos → 429 `OTP_MAX_ATTEMPTS`.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              additionalProperties: false
              required:
              - email
              - code
              properties:
                email:
                  type: string
                  format: email
                  maxLength: 254
                code:
                  type: string
                  minLength: 6
                  maxLength: 6
                  pattern: ^\d{6}$
                  example: '123456'
            examples:
              verificar_otp:
                summary: Código OTP recibido por correo
                value:
                  email: ana.perez@test.invalid
                  code: '123456'
      responses:
        '204':
          description: Correo verificado y cuenta activada.
        '400':
          $ref: '#/components/responses/BadRequest'
        '409':
          $ref: '#/components/responses/Conflict'
        '410':
          $ref: '#/components/responses/Gone'
        '422':
          $ref: '#/components/responses/ValidationError'
        '429':
          $ref: '#/components/responses/TooManyRequests'
  /api/v1/auth/resend-code:
    post:
      tags:
      - auth
      security: []
      summary: Reenviar código OTP de verificación (ST-SEC-01)
      description: Genera un nuevo OTP de verificación (`verify_email`), invalida códigos activos anteriores y encola
        el correo en `email_outbox` si la cuenta está en `pending_verification`. Responde 202 sin revelar si el correo
        existe. Límite de máximo 3 envíos por hora por cuenta/correo (429 `RATE_LIMITED`).
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              additionalProperties: false
              required:
              - email
              properties:
                email:
                  type: string
                  format: email
                  maxLength: 254
            examples:
              reenviar_otp:
                summary: Correo de la cuenta pendiente
                value:
                  email: ana.perez@test.invalid
      responses:
        '202':
          description: Solicitud aceptada. Cuerpo vacío; no revela el estado ni la existencia de la cuenta.
        '422':
          $ref: '#/components/responses/ValidationError'
        '429':
          $ref: '#/components/responses/TooManyRequests'
  /api/v1/auth/password/forgot:
    post:
      tags:
      - auth
      security: []
      summary: Solicitar recuperación de contraseña con OTP (ST-SEC-01)
      description: Si la cuenta existe y está `active`, invalida códigos previos, genera un OTP (`reset_password`) y
        encola el correo en `email_outbox`. Responde siempre 202 sin revelar si el correo existe (RF-AUT-09).
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              additionalProperties: false
              required:
              - email
              properties:
                email:
                  type: string
                  format: email
                  maxLength: 254
            examples:
              solicitar_recuperacion:
                summary: Correo para recuperación
                value:
                  email: ana.perez@test.invalid
      responses:
        '202':
          description: Solicitud aceptada. Cuerpo vacío; no revela si el correo existe.
        '422':
          $ref: '#/components/responses/ValidationError'
        '429':
          $ref: '#/components/responses/TooManyRequests'
  /api/v1/auth/password/reset:
    post:
      tags:
      - auth
      security: []
      summary: Restablecer contraseña con OTP (ST-SEC-01)
      description: Valida el código OTP (`reset_password`) y la nueva contraseña (10 a 128 caracteres), actualiza el
        hash Argon2id, marca el OTP como consumido, revoca las sesiones web vigentes y encola el aviso `password_changed`.
        Código inválido → 400 `OTP_INVALID`; ya usado → 409 `OTP_ALREADY_USED`; expirado → 410 `OTP_EXPIRED`; 5
        intentos → 429 `OTP_MAX_ATTEMPTS`.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              additionalProperties: false
              required:
              - email
              - code
              - new_password
              properties:
                email:
                  type: string
                  format: email
                  maxLength: 254
                code:
                  type: string
                  minLength: 6
                  maxLength: 6
                  pattern: ^\d{6}$
                  example: '123456'
                new_password:
                  type: string
                  format: password
                  minLength: 10
                  maxLength: 128
            examples:
              restablecer_clave:
                summary: OTP y nueva contraseña
                value:
                  email: ana.perez@test.invalid
                  code: '123456'
                  new_password: NuevaClaveEjemplo2026!
      responses:
        '204':
          description: Contraseña restablecida y sesiones web revocadas.
        '400':
          $ref: '#/components/responses/BadRequest'
        '409':
          $ref: '#/components/responses/Conflict'
        '410':
          $ref: '#/components/responses/Gone'
        '422':
          $ref: '#/components/responses/ValidationError'
        '429':
          $ref: '#/components/responses/TooManyRequests'
  /api/v1/machine/enroll:
    post:
      tags:
      - machine
      security: []
      summary: Enrolar el equipo con su clave pública (SEC-05)
      description: 'El equipo envía el código de un solo uso, su clave pública en JWK (EC P-256, o RSA de 2048,
        3072 o 4096 bits con e = 65537 para la clave no exportable del TPM, ST-SEC-04) y una prueba de posesión: la firma
        SHA-256 de los bytes UTF-8 de `enrollment_code` en base64url sin relleno (ECDSA en `r||s` de 64 bytes con
        EC; RSASSA-PKCS1-v1_5 del largo del módulo con RSA). La API valida el JWK (sin parte privada), verifica la firma, calcula la huella RFC 7638
        (`keyid`), marca el código como usado, pasa el equipo a `active` y audita `machine.enroll`. No
        entrega ninguna credencial: el equipo firma cada petición con su clave (SEC-14). Código inexistente, usado o vencido
        → 401 `ENROLLMENT_CODE_INVALID`; firma inválida → 401 `MACHINE_SIGNATURE_INVALID`; JWK inválido → 422; clave
        ya usada por otro equipo → 409 `CONFLICT`.'
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              additionalProperties: false
              required:
              - enrollment_code
              - jwk
              - proof
              properties:
                enrollment_code:
                  type: string
                  minLength: 8
                  maxLength: 64
                  description: Código de un solo uso; vence en 24 h.
                jwk:
                  $ref: '#/components/schemas/MachineJwk'
                proof:
                  type: string
                  description: Firma del código en base64url sin relleno. EC P-256 → `r||s` de 64 bytes; RSA →
                    RSASSA-PKCS1-v1_5 / SHA-256 del largo del módulo (256 bytes con 2048 bits).
                  example: MEUCIQ…
                hostname:
                  type: string
                  maxLength: 63
                  nullable: true
                app_version:
                  type: string
                  maxLength: 20
                  nullable: true
            examples:
              enrolamiento_ec_p256:
                summary: Enrolamiento con clave EC P-256
                value:
                  enrollment_code: ENR-ejemplo-codigo-24h
                  jwk:
                    kty: EC
                    crv: P-256
                    x: f83OJ3D2xF1Bg8vub9tLe1gHMzV76e8Tus9uPHvRVEU
                    y: x_FEzRu9m36HLN_tue659LNpXW6pCyStikYjKIWI5a0
                  proof: firma_r_s_64_bytes_base64url_sin_relleno_ejemplo
                  hostname: LAB3-PC12
                  app_version: 1.0.0
      responses:
        '201':
          description: Equipo enrolado.
          content:
            application/json:
              schema:
                type: object
                required:
                - machine_id
                - code
                - lab
                - mode
                - keyid
                properties:
                  machine_id:
                    type: string
                    format: uuid
                  code:
                    type: string
                    example: LAB3-PC12
                  lab:
                    type: string
                    nullable: true
                    example: Sala 3 · Bloque B
                  mode:
                    $ref: '#/components/schemas/MachineMode'
                  keyid:
                    type: string
                    description: Huella RFC 7638 del JWK (base64url de SHA-256).
                    example: NzbLsXh8uDCcd-6MNwXF4W_7noWXFZAfHkxZsRGC9Xs
              examples:
                enrolado:
                  summary: Equipo activado con huella RFC 7638
                  value:
                    machine_id: 2a1d9b80-5c4e-4d1a-8b2f-1c3d4e5f6a7b
                    code: LAB3-PC12
                    lab: Sala 3 · Bloque B
                    mode: passive
                    keyid: NzbLsXh8uDCcd-6MNwXF4W_7noWXFZAfHkxZsRGC9Xs
        '401':
          $ref: '#/components/responses/Unauthorized'
        '409':
          $ref: '#/components/responses/Conflict'
        '422':
          $ref: '#/components/responses/ValidationError'
        '429':
          $ref: '#/components/responses/TooManyRequests'
  /api/v1/machine/challenges:
    post:
      tags:
      - machine
      security:
      - machineSignature: []
      summary: Generar un reto QR para una máquina
      description: Crea un reto QR de un solo uso para el equipo identificado. Máximo 2 retos vigentes por equipo
        (RN-06).
      responses:
        '201':
          description: Reto QR creado correctamente.
          content:
            application/json:
              schema:
                type: object
                required:
                - challenge_id
                - qr_url
                - expires_at
                - rotate_after_s
                properties:
                  challenge_id: &id001
                    type: string
                    format: uuid
                  qr_url:
                    type: string
                    format: uri
                  expires_at: &id002
                    type: string
                    format: date-time
                  rotate_after_s:
                    type: integer
              examples:
                reto_qr:
                  summary: Reto QR vigente por 60 s (rotación cada 45 s)
                  value:
                    challenge_id: 9f8e7d6c-5b4a-4321-8765-1234567890ab
                    qr_url: https://internet-cafe-dev.vercel.app/s#qr-token-ejemplo
                    expires_at: '2026-12-04T15:01:00Z'
                    rotate_after_s: 45
        '401':
          $ref: '#/components/responses/Unauthorized'
        '403':
          $ref: '#/components/responses/Forbidden'
  /api/v1/machine/challenges/wait:
    get:
      tags:
      - machine
      security:
      - machineSignature: []
      summary: Espera en long-poll de la aprobación de un reto QR
      description: Mantiene la conexión abierta hasta que un estudiante reclame el reto QR del equipo o venza el
        timeout.
      parameters:
      - in: query
        name: timeout
        required: false
        schema:
          type: integer
          minimum: 1
          maximum: 25
          default: 25
        example: 25
      responses:
        '200':
          description: Respuesta de long-poll (sesión aprobada o en espera).
          content:
            application/json:
              schema:
                type: object
                required:
                - status
                properties:
                  status:
                    type: string
                    enum:
                    - approved
                    - waiting
                  session:
                    type: object
                    required:
                    - id
                    - status
                    - started_at
                    properties:
                      id: *id001
                      status:
                        type: string
                        example: active
                      started_at: *id002
                  user:
                    $ref: '#/components/schemas/StudentInfo'
                  recent_accesses:
                    type: array
                    items:
                      $ref: '#/components/schemas/RecentAccess'
              examples:
                aprobado:
                  summary: Sesión aprobada tras el escaneo del QR
                  value:
                    status: approved
                    session:
                      id: 4c5d6e7f-8a9b-4c0d-9e1f-2a3b4c5d6e7f
                      status: active
                      started_at: '2026-12-04T15:00:22Z'
                    user:
                      full_name: Ana Pérez
                      student_code_masked: 2021****34
                    recent_accesses:
                    - machine_code: LAB2-PC04
                      lab: Sala 2 · Bloque A
                      started_at: '2026-12-03T14:00:00Z'
                      ended_at: '2026-12-03T15:10:00Z'
                      duration_s: 4200
                en_espera:
                  summary: Venció el timeout sin confirmación
                  value:
                    status: waiting
        '401':
          $ref: '#/components/responses/Unauthorized'
        '403':
          $ref: '#/components/responses/Forbidden'
  /api/v1/scan/preview:
    post:
      tags:
      - scan
      security:
      - bearerAuth: []
      summary: Consultar vista previa de un reto QR
      description: Obtiene información del equipo antes de confirmar el acceso. No consume el reto. Exige el access
        token del estudiante; el usuario sale del token, nunca de una cabecera.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required:
              - token
              properties:
                token:
                  type: string
            examples:
              token_qr:
                summary: Token leído del fragmento del QR
                value:
                  token: qr-token-ejemplo
      responses:
        '200':
          description: Vista previa obtenida correctamente.
          content:
            application/json:
              schema:
                type: object
                required:
                - machine
                - expires_at
                - active_session
                properties:
                  machine:
                    type: object
                    required:
                    - code
                    - lab
                    properties:
                      code:
                        type: string
                      lab:
                        type: string
                  expires_at: *id002
                  active_session:
                    type: object
                    nullable: true
                    properties:
                      machine_code:
                        type: string
              examples:
                sin_sesion_previa:
                  summary: Estudiante sin sesión abierta en otro equipo
                  value:
                    machine:
                      code: LAB3-PC12
                      lab: Sala 3 · Bloque B
                    expires_at: '2026-12-04T15:01:00Z'
                    active_session: null
                con_sesion_previa:
                  summary: Estudiante con sesión abierta en otro equipo (se cerrará al confirmar)
                  value:
                    machine:
                      code: LAB3-PC12
                      lab: Sala 3 · Bloque B
                    expires_at: '2026-12-04T15:01:00Z'
                    active_session:
                      machine_code: LAB1-PC03
        '404':
          $ref: '#/components/responses/NotFound'
        '409':
          $ref: '#/components/responses/Conflict'
        '410':
          $ref: '#/components/responses/Gone'
        '401':
          $ref: '#/components/responses/Unauthorized'
        '403':
          $ref: '#/components/responses/Forbidden'
        '422':
          $ref: '#/components/responses/ValidationError'
  /api/v1/scan/claim:
    post:
      tags:
      - scan
      security:
      - bearerAuth: []
      summary: Confirmar acceso escaneando el QR (Claim)
      description: Reclama el reto QR y crea la sesión de acceso para el estudiante de forma atómica. Exige el access
        token del estudiante; el usuario sale del token, nunca de una cabecera.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required:
              - token
              properties:
                token:
                  type: string
            examples:
              confirmar_qr:
                summary: Confirmación con el token del QR
                value:
                  token: qr-token-ejemplo
      responses:
        '201':
          description: Sesión creada exitosamente.
          content:
            application/json:
              schema: &id003
                type: object
                required:
                - session
                properties:
                  session:
                    type: object
                    required:
                    - id
                    - status
                    - started_at
                    - machine
                    properties:
                      id: *id001
                      status:
                        type: string
                        example: active
                      started_at: *id002
                      machine:
                        type: object
                        required:
                        - id
                        - code
                        - lab
                        properties:
                          id: *id001
                          code:
                            type: string
                          lab:
                            type: string
              examples:
                sesion_creada:
                  summary: Nueva sesión iniciada
                  value:
                    session:
                      id: 4c5d6e7f-8a9b-4c0d-9e1f-2a3b4c5d6e7f
                      status: active
                      started_at: '2026-12-04T15:00:22Z'
                      machine:
                        id: 2a1d9b80-5c4e-4d1a-8b2f-1c3d4e5f6a7b
                        code: LAB3-PC12
                        lab: Sala 3 · Bloque B
        '200':
          description: Reintento idempotente exitoso (devuelve la sesión existente).
          content:
            application/json:
              schema: *id003
              examples:
                reintento_idempotente:
                  summary: Misma sesión devuelta al reintentar el mismo QR
                  value:
                    session:
                      id: 4c5d6e7f-8a9b-4c0d-9e1f-2a3b4c5d6e7f
                      status: active
                      started_at: '2026-12-04T15:00:22Z'
                      machine:
                        id: 2a1d9b80-5c4e-4d1a-8b2f-1c3d4e5f6a7b
                        code: LAB3-PC12
                        lab: Sala 3 · Bloque B
        '403':
          $ref: '#/components/responses/Forbidden'
        '404':
          $ref: '#/components/responses/NotFound'
        '409':
          $ref: '#/components/responses/Conflict'
        '410':
          $ref: '#/components/responses/Gone'
        '401':
          $ref: '#/components/responses/Unauthorized'
        '422':
          $ref: '#/components/responses/ValidationError'
        '429':
          $ref: '#/components/responses/TooManyRequests'
  /api/v1/machine/heartbeat:
    post:
      tags:
      - machine
      security: &id004
      - machineSignature: []
      summary: Latido del equipo (v0.2)
      description: 'El equipo lo envía cada 60 s. Devuelve la hora del servidor, el modo del equipo (`mode`) y el
        estado de su sesión. Es la vía por la que el equipo se entera de un cierre remoto (web, administrador o
        reemplazo): si no tiene sesión abierta y envía `session_id`, responde `ended` con `end_reason`. Solo equipos
        `active` pueden enviar latidos (RN-08). Toda marca de tiempo la fija el servidor (RN-01).'
      requestBody:
        required: false
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/HeartbeatRequest'
            examples:
              con_sesion:
                summary: Latido reportando sesión abierta
                value:
                  session_id: 4c5d6e7f-8a9b-4c0d-9e1f-2a3b4c5d6e7f
              sin_sesion:
                summary: Latido sin sesión abierta
                value: {}
      responses:
        '200':
          description: Latido registrado.
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/HeartbeatResponse'
              examples:
                sesion_activa:
                  summary: Sesión vigente en el servidor
                  value:
                    server_time: '2026-12-04T15:05:00Z'
                    mode: passive
                    session_status: active
                    session_id: 4c5d6e7f-8a9b-4c0d-9e1f-2a3b4c5d6e7f
                sesion_cerrada_remotamente:
                  summary: La sesión reportada ya cerró en el servidor
                  value:
                    server_time: '2026-12-04T15:06:00Z'
                    mode: passive
                    session_status: ended
                    session_id: 4c5d6e7f-8a9b-4c0d-9e1f-2a3b4c5d6e7f
                    end_reason: user_logout_web
                sin_sesion:
                  summary: El equipo no tiene sesión activa
                  value:
                    server_time: '2026-12-04T15:07:00Z'
                    mode: kiosk
                    session_status: none
        '401':
          $ref: '#/components/responses/Unauthorized'
        '403':
          $ref: '#/components/responses/Forbidden'
        '422':
          $ref: '#/components/responses/ValidationError'
  /api/v1/machine/sessions/current:
    get:
      tags:
      - machine
      security: *id004
      summary: Sesión actual del equipo (v0.2)
      description: Sesión abierta del equipo con el estudiante enmascarado y sus últimos accesos. 204 si el equipo
        no tiene sesión abierta.
      responses:
        '200':
          description: Sesión abierta.
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/CurrentSession'
              examples:
                sesion_actual:
                  summary: Sesión activa con últimos accesos
                  value:
                    session:
                      id: 4c5d6e7f-8a9b-4c0d-9e1f-2a3b4c5d6e7f
                      status: active
                      started_at: '2026-12-04T15:00:22Z'
                    user:
                      full_name: Ana Pérez
                      student_code_masked: 2021****34
                    recent_accesses:
                    - machine_code: LAB2-PC04
                      lab: Sala 2 · Bloque A
                      started_at: '2026-12-03T14:00:00Z'
                      ended_at: '2026-12-03T15:10:00Z'
                      duration_s: 4200
        '204':
          description: El equipo no tiene sesión abierta.
        '401':
          $ref: '#/components/responses/Unauthorized'
        '403':
          $ref: '#/components/responses/Forbidden'
  /api/v1/machine/sessions/current/end:
    post:
      tags:
      - machine
      security: *id004
      summary: Cerrar la sesión desde el equipo (v0.2)
      description: Cierra la sesión abierta del equipo con motivo `user_logout_pc` (por defecto) o `machine_shutdown`
        (apagado ordenado, mejor esfuerzo).
      requestBody:
        required: false
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/EndSessionRequest'
            examples:
              cierre_usuario:
                summary: Cierre voluntario del estudiante en el PC
                value:
                  reason: user_logout_pc
              apagado_equipo:
                summary: Apagado ordenado del equipo
                value:
                  reason: machine_shutdown
      responses:
        '200':
          description: Sesión cerrada.
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/EndedSession'
              examples:
                sesion_cerrada:
                  summary: Sesión cerrada desde el PC
                  value:
                    session:
                      id: 4c5d6e7f-8a9b-4c0d-9e1f-2a3b4c5d6e7f
                      status: closed
                      ended_at: '2026-12-04T15:45:00Z'
                      end_reason: user_logout_pc
        '401':
          $ref: '#/components/responses/Unauthorized'
        '403':
          $ref: '#/components/responses/Forbidden'
        '404':
          $ref: '#/components/responses/NotFound'
        '422':
          $ref: '#/components/responses/ValidationError'
  /api/v1/me:
    get:
      tags:
      - me
      security: &id005
      - bearerAuth: []
      summary: Perfil del usuario (v0.2)
      description: Perfil del usuario autenticado. El código de estudiante se devuelve enmascarado.
      responses:
        '200':
          description: Perfil.
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Profile'
              examples:
                perfil_estudiante:
                  summary: Perfil de estudiante activo
                  value:
                    id: 7b2c1a90-4f3d-4c8a-9b1e-0a2b3c4d5e6f
                    full_name: Ana Pérez
                    email: ana.perez@test.invalid
                    student_code_masked: 2021****34
                    role: student
                    status: active
        '401':
          $ref: '#/components/responses/Unauthorized'
        '403':
          $ref: '#/components/responses/Forbidden'
  /api/v1/me/password:
    patch:
      tags:
      - me
      security:
      - bearerAuth: []
      summary: Cambiar la contraseña propia (SEC-02)
      description: >-
        Cambia la contraseña del usuario autenticado. Exige la contraseña actual.
        La nueva debe tener entre 10 y 128 caracteres y ser distinta de la actual.
        Al cambiarla se cierran las demás sesiones web (refresh tokens); la sesión
        que hizo el cambio sigue abierta. Una contraseña actual incorrecta responde
        401 `AUTH_CURRENT_PASSWORD_INVALID` (RF-AUT-10); un token inválido responde
        401 `AUTH_INVALID_CREDENTIALS` y uno vencido 401 `AUTH_TOKEN_EXPIRED`, así que el
        cliente los distingue por `code` y no cierra la sesión por una contraseña mal
        escrita. La nueva
        igual a la actual o fuera de 10 a 128 caracteres responde 422
        `VALIDATION_ERROR`. Límite por cuenta, 429 `RATE_LIMITED`.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              additionalProperties: false
              required:
              - current_password
              - new_password
              properties:
                current_password:
                  type: string
                  format: password
                  minLength: 1
                  maxLength: 128
                new_password:
                  type: string
                  format: password
                  minLength: 10
                  maxLength: 128
            examples:
              cambio_clave:
                summary: Cambio de contraseña del usuario
                value:
                  current_password: ClaveActualEjemplo2026!
                  new_password: NuevaClaveEjemplo2026!
      responses:
        '204':
          description: Contraseña cambiada. Sin cuerpo.
        '401':
          $ref: '#/components/responses/Unauthorized'
        '403':
          $ref: '#/components/responses/Forbidden'
        '422':
          $ref: '#/components/responses/ValidationError'
        '429':
          description: Demasiados intentos. Espera lo indicado en `Retry-After`.
  /api/v1/me/sessions:
    get:
      tags:
      - me
      security: *id005
      summary: Historial de sesiones propias (v0.2)
      description: Historial paginado, de la más reciente a la más antigua.
      parameters:
      - &id006
        in: query
        name: limit
        schema:
          type: integer
          minimum: 1
          maximum: 100
          default: 20
      - &id007
        in: query
        name: offset
        schema:
          type: integer
          minimum: 0
          default: 0
      responses:
        '200':
          description: Página de sesiones.
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/MySessionsPage'
              examples:
                historial_paginado:
                  summary: Página con sesión activa y sesión cerrada
                  value:
                    items:
                    - id: 4c5d6e7f-8a9b-4c0d-9e1f-2a3b4c5d6e7f
                      machine_code: LAB3-PC12
                      lab: Sala 3 · Bloque B
                      started_at: '2026-12-04T15:00:22Z'
                      ended_at: null
                      end_reason: null
                      duration_s: null
                    - id: 1a2b3c4d-5e6f-4789-abcd-ef0123456789
                      machine_code: LAB2-PC04
                      lab: Sala 2 · Bloque A
                      started_at: '2026-12-03T14:00:00Z'
                      ended_at: '2026-12-03T15:10:00Z'
                      end_reason: user_logout_pc
                      duration_s: 4200
                    total: 2
                    limit: 20
                    offset: 0
        '401':
          $ref: '#/components/responses/Unauthorized'
        '403':
          $ref: '#/components/responses/Forbidden'
        '422':
          $ref: '#/components/responses/ValidationError'
  /api/v1/me/sessions/active:
    get:
      tags:
      - me
      security: *id005
      summary: Sesión activa propia (v0.2)
      description: 'Sesión abierta del usuario o `{"session": null}`.'
      responses:
        '200':
          description: Sesión activa o null.
          content:
            application/json:
              schema:
                type: object
                required:
                - session
                properties:
                  session:
                    description: Misma forma que MySession; null si no hay sesión abierta.
                    type: object
                    nullable: true
                    required:
                    - id
                    - machine_code
                    - lab
                    - started_at
                    properties:
                      id:
                        type: string
                        format: uuid
                      machine_code:
                        type: string
                      lab:
                        type: string
                      started_at:
                        type: string
                        format: date-time
                      ended_at:
                        type: string
                        format: date-time
                        nullable: true
                      end_reason:
                        type: string
                        enum:
                        - user_logout_pc
                        - user_logout_web
                        - superseded
                        - heartbeat_timeout
                        - admin_forced
                        - machine_shutdown
                        - null
                        nullable: true
                        description: Valores de SessionEndReason; null mientras la sesión sigue abierta.
                      duration_s:
                        type: integer
                        nullable: true
              examples:
                sesion_activa:
                  summary: Usuario con sesión abierta
                  value:
                    session:
                      id: 4c5d6e7f-8a9b-4c0d-9e1f-2a3b4c5d6e7f
                      machine_code: LAB3-PC12
                      lab: Sala 3 · Bloque B
                      started_at: '2026-12-04T15:00:22Z'
                      ended_at: null
                      end_reason: null
                      duration_s: null
                sin_sesion_activa:
                  summary: Usuario sin sesión abierta
                  value:
                    session: null
        '401':
          $ref: '#/components/responses/Unauthorized'
        '403':
          $ref: '#/components/responses/Forbidden'
  /api/v1/me/sessions/{id}/end:
    post:
      tags:
      - me
      security: *id005
      summary: Cerrar una sesión propia desde la web (v0.2)
      description: Cierra con motivo `user_logout_web`. Idempotente. El equipo se entera en su próximo latido (≤
        60 s). Una sesión ajena responde igual que una inexistente (404 `SESSION_NOT_FOUND`).
      parameters:
      - in: path
        name: id
        required: true
        schema: *id001
        example: 4c5d6e7f-8a9b-4c0d-9e1f-2a3b4c5d6e7f
      responses:
        '200':
          description: Sesión (cerrada).
          content:
            application/json:
              schema:
                type: object
                required:
                - session
                properties:
                  session:
                    $ref: '#/components/schemas/MySession'
              examples:
                cerrada_desde_web:
                  summary: Sesión cerrada por el usuario desde la web
                  value:
                    session:
                      id: 4c5d6e7f-8a9b-4c0d-9e1f-2a3b4c5d6e7f
                      machine_code: LAB3-PC12
                      lab: Sala 3 · Bloque B
                      started_at: '2026-12-04T15:00:22Z'
                      ended_at: '2026-12-04T15:30:00Z'
                      end_reason: user_logout_web
                      duration_s: 1778
        '401':
          $ref: '#/components/responses/Unauthorized'
        '403':
          $ref: '#/components/responses/Forbidden'
        '404':
          $ref: '#/components/responses/NotFound'
        '422':
          $ref: '#/components/responses/ValidationError'
  /api/v1/admin/labs:
    get:
      tags:
      - admin
      security: *id005
      summary: Listar salas (v0.2)
      parameters:
      - *id006
      - *id007
      responses:
        '200':
          description: Página de salas.
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/LabsPage'
              examples:
                pagina_salas:
                  summary: Listado paginado de salas
                  value:
                    items:
                    - id: 8f14e45f-eaab-4c3b-9c2d-112233445566
                      name: Sala 3 · Bloque B
                      building: Bloque B
                    total: 1
                    limit: 20
                    offset: 0
        '401':
          $ref: '#/components/responses/Unauthorized'
        '403':
          $ref: '#/components/responses/Forbidden'
    post:
      tags:
      - admin
      security: *id005
      summary: Crear una sala (v0.2)
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/LabCreate'
            examples:
              crear_sala:
                summary: Nueva sala de cómputo
                value:
                  name: Sala 3 · Bloque B
                  building: Bloque B
      responses:
        '201':
          description: Sala creada.
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Lab'
              examples:
                sala_creada:
                  summary: Sala creada correctamente
                  value:
                    id: 8f14e45f-eaab-4c3b-9c2d-112233445566
                    name: Sala 3 · Bloque B
                    building: Bloque B
        '401':
          $ref: '#/components/responses/Unauthorized'
        '403':
          $ref: '#/components/responses/Forbidden'
        '409':
          $ref: '#/components/responses/Conflict'
        '422':
          $ref: '#/components/responses/ValidationError'
  /api/v1/admin/labs/{id}:
    patch:
      tags:
      - admin
      security: *id005
      summary: Editar nombre o edificio de una sala (BE-12)
      parameters:
      - in: path
        name: id
        required: true
        schema: *id001
        example: 8f14e45f-eaab-4c3b-9c2d-112233445566
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/LabPatch'
            examples:
              renombrar_sala:
                summary: Actualización de nombre y edificio
                value:
                  name: Sala 3 · Edificio Ingeniería
                  building: Edificio Ingeniería
      responses:
        '200':
          description: Sala actualizada.
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Lab'
              examples:
                sala_actualizada:
                  summary: Sala modificada
                  value:
                    id: 8f14e45f-eaab-4c3b-9c2d-112233445566
                    name: Sala 3 · Edificio Ingeniería
                    building: Edificio Ingeniería
        '401':
          $ref: '#/components/responses/Unauthorized'
        '403':
          $ref: '#/components/responses/Forbidden'
        '404':
          $ref: '#/components/responses/NotFound'
        '409':
          $ref: '#/components/responses/Conflict'
        '422':
          $ref: '#/components/responses/ValidationError'
  /api/v1/admin/machines:
    post:
      tags:
      - admin
      security: *id005
      summary: Crear un equipo (BE-12)
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/MachineCreate'
            examples:
              crear_equipo:
                summary: Nuevo equipo en modo pasivo
                value:
                  code: LAB3-PC12
                  lab_id: 8f14e45f-eaab-4c3b-9c2d-112233445566
                  mode: passive
      responses:
        '201':
          description: Equipo creado en estado pending_enrollment.
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Machine'
              examples:
                equipo_pendiente:
                  summary: Equipo pendiente de enrolar
                  value:
                    id: 2a1d9b80-5c4e-4d1a-8b2f-1c3d4e5f6a7b
                    code: LAB3-PC12
                    hostname: null
                    lab_id: 8f14e45f-eaab-4c3b-9c2d-112233445566
                    lab: Sala 3 · Bloque B
                    status: pending_enrollment
                    mode: passive
                    app_version: null
                    enrolled_at: null
                    last_seen_at: null
        '401':
          $ref: '#/components/responses/Unauthorized'
        '403':
          $ref: '#/components/responses/Forbidden'
        '404':
          $ref: '#/components/responses/NotFound'
        '409':
          $ref: '#/components/responses/Conflict'
        '422':
          $ref: '#/components/responses/ValidationError'
    get:
      tags:
      - admin
      security: *id005
      summary: Listar equipos (v0.2)
      parameters:
      - in: query
        name: lab_id
        schema: *id001
        example: 8f14e45f-eaab-4c3b-9c2d-112233445566
      - in: query
        name: status
        schema:
          $ref: '#/components/schemas/MachineStatus'
        example: active
      - *id006
      - *id007
      responses:
        '200':
          description: Página de equipos.
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/MachinesPage'
              examples:
                pagina_equipos:
                  summary: Listado de equipos
                  value:
                    items:
                    - id: 2a1d9b80-5c4e-4d1a-8b2f-1c3d4e5f6a7b
                      code: LAB3-PC12
                      hostname: LAB3-PC12
                      lab_id: 8f14e45f-eaab-4c3b-9c2d-112233445566
                      lab: Sala 3 · Bloque B
                      status: active
                      mode: passive
                      app_version: 1.0.0
                      enrolled_at: '2026-12-01T10:00:00Z'
                      last_seen_at: '2026-12-04T15:05:00Z'
                    total: 1
                    limit: 20
                    offset: 0
        '401':
          $ref: '#/components/responses/Unauthorized'
        '403':
          $ref: '#/components/responses/Forbidden'
        '422':
          $ref: '#/components/responses/ValidationError'
  /api/v1/admin/machines/{id}:
    patch:
      tags:
      - admin
      security: *id005
      summary: Editar sala, modo o estado de un equipo (v0.2)
      description: 'Deshabilitar un equipo (`status: disabled`) cancela sus retos pendientes y cierra su sesión
        abierta con `admin_forced` (RN-08). Activar un equipo que no se enroló responde 409 `CONFLICT`;
        si además estaba `disabled`, queda en `pending_enrollment` para enrolarlo de nuevo.'
      parameters:
      - in: path
        name: id
        required: true
        schema: *id001
        example: 2a1d9b80-5c4e-4d1a-8b2f-1c3d4e5f6a7b
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/MachinePatch'
            examples:
              cambiar_modo:
                summary: Cambiar equipo a modo kiosco
                value:
                  mode: kiosk
              deshabilitar_equipo:
                summary: Deshabilitar equipo por mantenimiento
                value:
                  status: disabled
      responses:
        '200':
          description: Equipo actualizado.
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Machine'
              examples:
                equipo_actualizado:
                  summary: Equipo en modo kiosco
                  value:
                    id: 2a1d9b80-5c4e-4d1a-8b2f-1c3d4e5f6a7b
                    code: LAB3-PC12
                    hostname: LAB3-PC12
                    lab_id: 8f14e45f-eaab-4c3b-9c2d-112233445566
                    lab: Sala 3 · Bloque B
                    status: active
                    mode: kiosk
                    app_version: 1.0.0
                    enrolled_at: '2026-12-01T10:00:00Z'
                    last_seen_at: '2026-12-04T15:05:00Z'
        '401':
          $ref: '#/components/responses/Unauthorized'
        '403':
          $ref: '#/components/responses/Forbidden'
        '404':
          $ref: '#/components/responses/NotFound'
        '409':
          $ref: '#/components/responses/Conflict'
        '422':
          $ref: '#/components/responses/ValidationError'
  /api/v1/admin/machines/{id}/enrollment-code:
    post:
      tags:
      - admin
      security: *id005
      summary: Generar un código de enrolamiento (BE-13)
      description: 'Genera un código de un solo uso que vence en 24 h. Los códigos anteriores sin usar del equipo
        dejan de servir. El código se muestra solo en esta respuesta (la API guarda su hash), que lleva `Cache-Control:
        no-store`. Audita `machine_enrollment_code_created`. Equipo deshabilitado → 409 `CONFLICT`.'
      parameters:
      - in: path
        name: id
        required: true
        schema: *id001
        example: 2a1d9b80-5c4e-4d1a-8b2f-1c3d4e5f6a7b
      responses:
        '201':
          description: Código generado.
          headers:
            Cache-Control:
              schema:
                type: string
                enum:
                - no-store
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/EnrollmentCode'
              examples:
                codigo_generado:
                  summary: Código único válido por 24 horas
                  value:
                    machine_id: 2a1d9b80-5c4e-4d1a-8b2f-1c3d4e5f6a7b
                    code: ENR-ejemplo-codigo-24h
                    expires_at: '2026-12-05T15:00:00Z'
        '401':
          $ref: '#/components/responses/Unauthorized'
        '403':
          $ref: '#/components/responses/Forbidden'
        '404':
          $ref: '#/components/responses/NotFound'
        '409':
          $ref: '#/components/responses/Conflict'
        '422':
          $ref: '#/components/responses/ValidationError'
  /api/v1/admin/machines/{id}/revoke-key:
    post:
      tags:
      - admin
      security: *id005
      summary: Revocar la clave de un equipo (BE-13)
      description: 'Borra la clave pública, invalida los códigos de enrolamiento sin usar,
        cancela los retos pendientes y cierra la sesión abierta con `admin_forced`. El equipo queda en `pending_enrollment`;
        si estaba `disabled`, conserva ese estado (RN-08). Es idempotente. Audita `machine_key_revoked`.'
      parameters:
      - in: path
        name: id
        required: true
        schema: *id001
        example: 2a1d9b80-5c4e-4d1a-8b2f-1c3d4e5f6a7b
      responses:
        '200':
          description: Equipo sin credenciales.
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Machine'
              examples:
                clave_revocada:
                  summary: Equipo vuelto a pending_enrollment
                  value:
                    id: 2a1d9b80-5c4e-4d1a-8b2f-1c3d4e5f6a7b
                    code: LAB3-PC12
                    hostname: LAB3-PC12
                    lab_id: 8f14e45f-eaab-4c3b-9c2d-112233445566
                    lab: Sala 3 · Bloque B
                    status: pending_enrollment
                    mode: passive
                    app_version: 1.0.0
                    enrolled_at: null
                    last_seen_at: '2026-12-04T15:05:00Z'
        '401':
          $ref: '#/components/responses/Unauthorized'
        '403':
          $ref: '#/components/responses/Forbidden'
        '404':
          $ref: '#/components/responses/NotFound'
        '422':
          $ref: '#/components/responses/ValidationError'
  /api/v1/admin/sessions:
    get:
      tags:
      - admin
      security: *id005
      summary: Consultar accesos con filtros (v0.2)
      parameters:
      - in: query
        name: machine_code
        schema:
          type: string
          maxLength: 40
        example: LAB3-PC12
      - in: query
        name: lab_id
        schema: *id001
      - in: query
        name: state
        schema:
          type: string
          enum:
          - active
          - ended
        example: active
      - in: query
        name: started_from
        schema: *id002
        description: Inclusivo. Sin zona horaria se interpreta como UTC.
        example: '2026-12-04T00:00:00Z'
      - in: query
        name: started_to
        schema: *id002
        description: Exclusivo. Sin zona horaria se interpreta como UTC.
        example: '2026-12-05T00:00:00Z'
      - in: query
        name: student
        description: Correo o código exacto del estudiante (búsqueda por blind index).
        schema:
          type: string
          maxLength: 80
        example: ana.perez@test.invalid
      - *id006
      - *id007
      responses:
        '200':
          description: Página de sesiones.
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/AdminSessionsPage'
              examples:
                pagina_accesos:
                  summary: Accesos filtrados
                  value:
                    items:
                    - id: 4c5d6e7f-8a9b-4c0d-9e1f-2a3b4c5d6e7f
                      user:
                        id: 7b2c1a90-4f3d-4c8a-9b1e-0a2b3c4d5e6f
                        full_name: Ana Pérez
                        student_code_masked: 2021****34
                      machine_code: LAB3-PC12
                      lab: Sala 3 · Bloque B
                      started_at: '2026-12-04T15:00:22Z'
                      last_heartbeat_at: '2026-12-04T15:05:00Z'
                      ended_at: null
                      end_reason: null
                      duration_s: null
                    total: 1
                    limit: 20
                    offset: 0
        '401':
          $ref: '#/components/responses/Unauthorized'
        '403':
          $ref: '#/components/responses/Forbidden'
        '422':
          $ref: '#/components/responses/ValidationError'
  /api/v1/admin/sessions/{id}/end:
    post:
      tags:
      - admin
      security: *id005
      summary: Cierre forzado de una sesión (v0.2)
      description: Cierra con motivo `admin_forced`. Idempotente. El equipo se entera en su próximo latido (≤ 60
        s).
      parameters:
      - in: path
        name: id
        required: true
        schema: *id001
        example: 4c5d6e7f-8a9b-4c0d-9e1f-2a3b4c5d6e7f
      responses:
        '200':
          description: Sesión (cerrada).
          content:
            application/json:
              schema:
                type: object
                required:
                - session
                properties:
                  session:
                    $ref: '#/components/schemas/AdminSession'
              examples:
                sesion_forzada:
                  summary: Sesión cerrada por el administrador
                  value:
                    session:
                      id: 4c5d6e7f-8a9b-4c0d-9e1f-2a3b4c5d6e7f
                      user:
                        id: 7b2c1a90-4f3d-4c8a-9b1e-0a2b3c4d5e6f
                        full_name: Ana Pérez
                        student_code_masked: 2021****34
                      machine_code: LAB3-PC12
                      lab: Sala 3 · Bloque B
                      started_at: '2026-12-04T15:00:22Z'
                      last_heartbeat_at: '2026-12-04T15:05:00Z'
                      ended_at: '2026-12-04T15:08:00Z'
                      end_reason: admin_forced
                      duration_s: 458
        '401':
          $ref: '#/components/responses/Unauthorized'
        '403':
          $ref: '#/components/responses/Forbidden'
        '404':
          $ref: '#/components/responses/NotFound'
        '422':
          $ref: '#/components/responses/ValidationError'
  /api/v1/admin/sessions/export:
    get:
      tags:
      - admin
      security: *id005
      summary: Exportar accesos a CSV (ST-BE-03)
      description: Exporta los accesos filtrados. Devuelve un archivo CSV (UTF-8 con BOM, separador coma).
      parameters:
      - in: query
        name: machine_code
        schema:
          type: string
          maxLength: 40
        example: LAB3-PC12
      - in: query
        name: lab_id
        schema: *id001
      - in: query
        name: state
        schema:
          type: string
          enum:
          - active
          - ended
        example: ended
      - in: query
        name: started_from
        schema: *id002
        description: Inclusivo. Sin zona horaria se interpreta como UTC.
        example: '2026-12-04T00:00:00Z'
      - in: query
        name: started_to
        schema: *id002
        description: Exclusivo. Sin zona horaria se interpreta como UTC.
        example: '2026-12-05T00:00:00Z'
      - in: query
        name: student
        description: Correo o código exacto del estudiante (búsqueda por blind index).
        schema:
          type: string
          maxLength: 80
      responses:
        '200':
          description: Archivo CSV.
          content:
            text/csv:
              schema:
                type: string
              examples:
                csv_accesos:
                  summary: Archivo CSV de accesos (UTF-8 con BOM)
                  value: |
                    Estudiante,Código,Equipo,Sala,Inicio,Fin,Duración (min),Motivo de cierre
                    Ana Pérez,2021****34,LAB3-PC12,Sala 3 · Bloque B,2026-12-04 09:00:00,2026-12-04 09:45:00,45,user_logout_pc
        '401':
          $ref: '#/components/responses/Unauthorized'
        '403':
          $ref: '#/components/responses/Forbidden'
        '422':
          $ref: '#/components/responses/ValidationError'
  /api/v1/admin/users:
    get:
      tags:
      - admin
      security: *id005
      summary: Listar y buscar usuarios (ST-BE-02)
      description: >-
        Lista usuarios paginados, del más reciente al más antiguo. Con email o
        student_code hace una búsqueda exacta por índice ciego (HMAC-SHA256); el
        correo se recorta y pasa a minúsculas, como en el registro. Un usuario cuyos
        datos no se pueden descifrar sale con email y nombre por defecto.
      parameters:
      - in: query
        name: email
        schema:
          type: string
          maxLength: 254
        required: false
        description: Correo electrónico exacto.
        example: ana.perez@test.invalid
      - in: query
        name: student_code
        schema:
          type: string
          maxLength: 40
        required: false
        description: Código de estudiante exacto.
      - in: query
        name: limit
        schema:
          type: integer
          minimum: 1
          maximum: 100
          default: 20
        required: false
      - in: query
        name: offset
        schema:
          type: integer
          minimum: 0
          default: 0
        required: false
      responses:
        '200':
          description: Página de usuarios.
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/AdminUsersPage'
              examples:
                pagina_usuarios:
                  summary: Listado paginado de usuarios
                  value:
                    items:
                    - id: 7b2c1a90-4f3d-4c8a-9b1e-0a2b3c4d5e6f
                      email: ana.perez@test.invalid
                      full_name: Ana Pérez
                      student_code_masked: 2021****34
                      role: student
                      status: active
                      created_at: '2026-11-15T12:00:00Z'
                    total: 1
                    limit: 20
                    offset: 0
        '401':
          $ref: '#/components/responses/Unauthorized'
        '403':
          $ref: '#/components/responses/Forbidden'
        '422':
          $ref: '#/components/responses/ValidationError'
  /api/v1/admin/users/{id}:
    patch:
      tags:
      - admin
      security: *id005
      summary: Editar rol o estado de un usuario (ST-BE-02)
      description: >-
        Edita role, status o ambos. Bloquear (status=blocked) hace lo mismo que
        admin_cli block-user: revoca todos los refresh tokens y cierra la sesión de
        acceso abierta con motivo admin_forced, auditada como session_ended
        (RF-ADM-08, RF-ADM-09, RN-12). Bloquear una cuenta ya bloqueada vuelve a
        cortar lo que haya quedado abierto. El administrador que hace la petición no
        puede quitarse el rol, bloquearse ni dejarse pendiente de verificación (409).
      parameters:
      - in: path
        name: id
        required: true
        schema: *id001
        example: 7b2c1a90-4f3d-4c8a-9b1e-0a2b3c4d5e6f
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/UserPatch'
            examples:
              bloquear_usuario:
                summary: Bloquear cuenta de estudiante
                value:
                  status: blocked
              promover_admin:
                summary: Asignar rol de administrador
                value:
                  role: admin
      responses:
        '200':
          description: Usuario actualizado.
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/AdminUser'
              examples:
                usuario_actualizado:
                  summary: Usuario bloqueado
                  value:
                    id: 7b2c1a90-4f3d-4c8a-9b1e-0a2b3c4d5e6f
                    email: ana.perez@test.invalid
                    full_name: Ana Pérez
                    student_code_masked: 2021****34
                    role: student
                    status: blocked
                    created_at: '2026-11-15T12:00:00Z'
        '401':
          $ref: '#/components/responses/Unauthorized'
        '403':
          $ref: '#/components/responses/Forbidden'
        '404':
          $ref: '#/components/responses/NotFound'
        '409':
          $ref: '#/components/responses/Conflict'
        '422':
          $ref: '#/components/responses/ValidationError'
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
      description: Access token ES256 de 10 min (SEC-00). Rutas /me y /admin; /admin exige además `role = admin`.
    machineSignature:
      type: apiKey
      in: header
      name: Signature
      description: 'Única autenticación del equipo (RFC 9421 + RFC 9530). Cabeceras: `Content-Digest: sha-256=:<base64>:`, `Signature-Input:
        sig1=("@method" "@target-uri" "content-digest");created=<epoch>;nonce="<id>";keyid="<thumbprint>";alg="ecdsa-p256-sha256"`
        y `Signature: sig1=:<r||s 64 bytes base64>:`. Con una clave RSA enrolada (TPM, ST-SEC-04) `alg="rsa-v1_5-sha256"`
        y la firma mide lo que el módulo; el `alg` debe ser el del tipo de la clave. Tolerancia de reloj ±30 s (`MACHINE_CLOCK_SKEW`), nonce no
        repetido en 60 s, firma inválida o repetida → `MACHINE_SIGNATURE_INVALID`. Una petición con
        `X-Machine-Key` y sin firma responde 401 (SEC-14).'
  schemas:
    ProblemDetail:
      type: object
      description: Error RFC 9457. Toda respuesta 4xx/5xx usa este esquema con `application/problem+json`. Nunca
        incluye credenciales, tokens, el valor enviado (`input`) ni trazas.
      required:
      - type
      - title
      - status
      - code
      - detail
      - instance
      properties:
        type:
          type: string
          format: uri
          example: https://errors.internet-cafe.example/challenge-expired
        title:
          type: string
          example: El código QR expiró
        status:
          type: integer
          example: 410
        code:
          type: string
          description: Código estable del catálogo (SRS §10.5).
          example: CHALLENGE_EXPIRED
        detail:
          type: string
          example: Escanea el código nuevo del equipo.
        instance:
          type: string
          description: Ruta de la petición, sin query string.
          example: /api/v1/scan/claim
        errors:
          type: array
          description: Solo en 422.
          items:
            $ref: '#/components/schemas/FieldError'
    FieldError:
      type: object
      required:
      - field
      - message
      properties:
        field:
          type: string
          example: body.password
        message:
          type: string
          example: String should have at least 12 characters
    StudentInfo:
      type: object
      required:
      - full_name
      - student_code_masked
      properties:
        full_name:
          type: string
          example: Ana Pérez
        student_code_masked:
          type: string
          example: 2021****34
    RecentAccess:
      type: object
      required:
      - machine_code
      - lab
      - started_at
      - ended_at
      - duration_s
      properties:
        machine_code:
          type: string
        lab:
          type: string
        started_at: *id002
        ended_at: *id002
        duration_s:
          type: integer
    SessionEndReason:
      type: string
      enum:
      - user_logout_pc
      - user_logout_web
      - superseded
      - heartbeat_timeout
      - admin_forced
      - machine_shutdown
    MachineStatus:
      type: string
      enum:
      - pending_enrollment
      - active
      - disabled
    MachineMode:
      type: string
      enum:
      - passive
      - kiosk
    HeartbeatRequest:
      type: object
      additionalProperties: false
      properties:
        session_id:
          type: string
          format: uuid
          nullable: true
          description: Sesión que el equipo cree tener abierta. Permite informarle un cierre remoto.
    HeartbeatResponse:
      type: object
      required:
      - server_time
      - mode
      - session_status
      properties:
        server_time: *id002
        mode:
          $ref: '#/components/schemas/MachineMode'
        session_status:
          type: string
          enum:
          - active
          - ended
          - none
          description: '`active`: hay sesión abierta. `ended`: la sesión indicada en la petición ya cerró (ver `end_reason`).
            `none`: no hay sesión.'
        session_id:
          type: string
          format: uuid
          description: Sesión abierta actual (`active`) o la indicada en la petición (`ended`). Si difiere de la
            que el equipo tiene, debe resincronizar con GET /machine/sessions/current.
        end_reason:
          $ref: '#/components/schemas/SessionEndReason'
    CurrentSession:
      type: object
      required:
      - session
      - user
      - recent_accesses
      properties:
        session:
          type: object
          required:
          - id
          - status
          - started_at
          properties:
            id: *id001
            status:
              type: string
              enum:
              - active
            started_at: *id002
        user:
          $ref: '#/components/schemas/StudentInfo'
        recent_accesses:
          type: array
          items:
            $ref: '#/components/schemas/RecentAccess'
    EndSessionRequest:
      type: object
      additionalProperties: false
      properties:
        reason:
          type: string
          enum:
          - user_logout_pc
          - machine_shutdown
          default: user_logout_pc
    EndedSession:
      type: object
      required:
      - session
      properties:
        session:
          type: object
          required:
          - id
          - status
          - ended_at
          - end_reason
          properties:
            id: *id001
            status:
              type: string
              enum:
              - closed
            ended_at: *id002
            end_reason:
              $ref: '#/components/schemas/SessionEndReason'
    Profile:
      type: object
      required:
      - id
      - full_name
      - email
      - student_code_masked
      - role
      - status
      properties:
        id: *id001
        full_name:
          type: string
        email:
          type: string
          format: email
        student_code_masked:
          type: string
        role:
          type: string
          enum:
          - student
          - admin
        status:
          type: string
          enum:
          - pending_verification
          - active
          - blocked
    MySession:
      type: object
      required:
      - id
      - machine_code
      - lab
      - started_at
      properties:
        id: *id001
        machine_code:
          type: string
        lab:
          type: string
        started_at: *id002
        ended_at:
          type: string
          format: date-time
          nullable: true
        end_reason:
          type: string
          enum:
          - user_logout_pc
          - user_logout_web
          - superseded
          - heartbeat_timeout
          - admin_forced
          - machine_shutdown
          - null
          nullable: true
          description: Valores de SessionEndReason; null mientras la sesión sigue abierta.
        duration_s:
          type: integer
          nullable: true
    MySessionsPage:
      type: object
      required:
      - items
      - total
      - limit
      - offset
      properties:
        items:
          type: array
          items:
            $ref: '#/components/schemas/MySession'
        total:
          type: integer
        limit:
          type: integer
        offset:
          type: integer
    LabCreate:
      type: object
      additionalProperties: false
      required:
      - name
      properties:
        name:
          type: string
          minLength: 1
          maxLength: 80
        building:
          type: string
          maxLength: 80
          nullable: true
    LabPatch:
      type: object
      additionalProperties: false
      minProperties: 1
      properties:
        name:
          type: string
          minLength: 1
          maxLength: 80
        building:
          type: string
          maxLength: 80
          nullable: true
    Lab:
      type: object
      required:
      - id
      - name
      properties:
        id: *id001
        name:
          type: string
        building:
          type: string
          nullable: true
    LabsPage:
      type: object
      required:
      - items
      - total
      - limit
      - offset
      properties:
        items:
          type: array
          items:
            $ref: '#/components/schemas/Lab'
        total:
          type: integer
        limit:
          type: integer
        offset:
          type: integer
    MachineCreate:
      type: object
      additionalProperties: false
      required:
      - code
      properties:
        code:
          type: string
          minLength: 1
          maxLength: 40
        lab_id:
          type: string
          format: uuid
          nullable: true
        mode:
          $ref: '#/components/schemas/MachineMode'
    EnrollmentCode:
      type: object
      required:
      - machine_id
      - code
      - expires_at
      properties:
        machine_id: *id001
        code:
          type: string
          description: Código de un solo uso; se muestra solo una vez.
        expires_at: *id002
    MachinePatch:
      type: object
      additionalProperties: false
      minProperties: 1
      properties:
        lab_id:
          type: string
          format: uuid
          nullable: true
          description: null desasigna la sala.
        mode:
          $ref: '#/components/schemas/MachineMode'
        status:
          type: string
          enum:
          - active
          - disabled
    Machine:
      type: object
      required:
      - id
      - code
      - status
      - mode
      properties:
        id: *id001
        code:
          type: string
        hostname:
          type: string
          nullable: true
        lab_id:
          type: string
          format: uuid
          nullable: true
        lab:
          type: string
          nullable: true
        status:
          $ref: '#/components/schemas/MachineStatus'
        mode:
          $ref: '#/components/schemas/MachineMode'
        app_version:
          type: string
          nullable: true
        enrolled_at:
          type: string
          format: date-time
          nullable: true
        last_seen_at:
          type: string
          format: date-time
          nullable: true
    MachinesPage:
      type: object
      required:
      - items
      - total
      - limit
      - offset
      properties:
        items:
          type: array
          items:
            $ref: '#/components/schemas/Machine'
        total:
          type: integer
        limit:
          type: integer
        offset:
          type: integer
    AdminSession:
      type: object
      required:
      - id
      - user
      - machine_code
      - lab
      - started_at
      - last_heartbeat_at
      properties:
        id: *id001
        user:
          type: object
          required:
          - id
          - full_name
          - student_code_masked
          properties:
            id: *id001
            full_name:
              type: string
            student_code_masked:
              type: string
        machine_code:
          type: string
        lab:
          type: string
        started_at: *id002
        last_heartbeat_at: *id002
        ended_at:
          type: string
          format: date-time
          nullable: true
        end_reason:
          type: string
          enum:
          - user_logout_pc
          - user_logout_web
          - superseded
          - heartbeat_timeout
          - admin_forced
          - machine_shutdown
          - null
          nullable: true
          description: Valores de SessionEndReason; null mientras la sesión sigue abierta.
        duration_s:
          type: integer
          nullable: true
    AdminSessionsPage:
      type: object
      required:
      - items
      - total
      - limit
      - offset
      properties:
        items:
          type: array
          items:
            $ref: '#/components/schemas/AdminSession'
        total:
          type: integer
        limit:
          type: integer
        offset:
          type: integer
    AccessToken:
      type: object
      description: Access token ES256 de 10 min. El cliente lo guarda en memoria; el refresh viaja solo en la cookie
        `__Secure-rt`.
      required:
      - access_token
      - token_type
      - expires_in
      properties:
        access_token:
          type: string
          example: eyJhbGciOiJFUzI1NiJ9…
        token_type:
          type: string
          enum:
          - Bearer
        expires_in:
          type: integer
          description: Segundos de vida del access token.
          example: 600
    SessionUser:
      type: object
      required:
      - id
      - full_name
      - role
      properties:
        id:
          type: string
          format: uuid
        full_name:
          type: string
          example: Ana Pérez
        role:
          type: string
          enum:
          - student
          - admin
    LoginResponse:
      allOf:
      - $ref: '#/components/schemas/AccessToken'
      - type: object
        required:
        - user
        properties:
          user:
            $ref: '#/components/schemas/SessionUser'
    MachineJwk:
      description: Clave pública del equipo (RFC 7517). EC P-256 (clave PKCS12) o RSA (clave no exportable del TPM,
        ST-SEC-04). No puede incluir la parte privada.
      oneOf:
      - $ref: '#/components/schemas/MachineJwkEc'
      - $ref: '#/components/schemas/MachineJwkRsa'
      discriminator:
        propertyName: kty
        mapping:
          EC: '#/components/schemas/MachineJwkEc'
          RSA: '#/components/schemas/MachineJwkRsa'
    MachineJwkEc:
      type: object
      description: Clave pública EC P-256 (RFC 7517). No puede incluir la parte privada (`d`).
      required:
      - kty
      - crv
      - x
      - y
      additionalProperties: false
      properties:
        kty:
          type: string
          enum:
          - EC
        crv:
          type: string
          enum:
          - P-256
        x:
          type: string
          description: Coordenada x en base64url sin relleno (32 bytes).
          example: f83OJ3D2xF1Bg8vub9tLe1gHMzV76e8Tus9uPHvRVEU
        y:
          type: string
          description: Coordenada y en base64url sin relleno (32 bytes).
          example: x_FEzRu9m36HLN_tue659LNpXW6pCyStikYjKIWI5a0
    MachineJwkRsa:
      type: object
      description: Clave pública RSA (RFC 7518 §6.3) de 2048, 3072 o 4096 bits con exponente 65537. Es la clave no
        exportable del TPM (HU-28). No puede incluir la parte privada (`d`, `p`, `q`, `dp`, `dq`, `qi`).
      required:
      - kty
      - n
      - e
      additionalProperties: false
      properties:
        kty:
          type: string
          enum:
          - RSA
        n:
          type: string
          minLength: 342
          maxLength: 683
          description: Módulo en base64url sin relleno y sin ceros a la izquierda.
        e:
          type: string
          enum:
          - AQAB
          description: Exponente público 65537 en base64url.
    AdminUser:
      type: object
      required:
      - id
      - email
      - full_name
      - student_code_masked
      - role
      - status
      - created_at
      properties:
        id:
          type: string
          format: uuid
        email:
          type: string
        full_name:
          type: string
        student_code_masked:
          type: string
          description: Código enmascarado; nunca el código completo.
        role:
          type: string
          enum:
          - student
          - admin
        status:
          type: string
          enum:
          - pending_verification
          - active
          - blocked
        created_at:
          type: string
          format: date-time
    AdminUsersPage:
      type: object
      required:
      - items
      - total
      - limit
      - offset
      properties:
        items:
          type: array
          items:
            $ref: '#/components/schemas/AdminUser'
        total:
          type: integer
        limit:
          type: integer
        offset:
          type: integer
    UserPatch:
      type: object
      description: Campos a modificar (al menos uno; ninguno admite null).
      additionalProperties: false
      minProperties: 1
      properties:
        role:
          type: string
          enum:
          - student
          - admin
        status:
          type: string
          enum:
          - pending_verification
          - active
          - blocked
  responses:
    BadRequest:
      description: Petición inválida.
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/ProblemDetail'
          examples:
            otp_invalido:
              summary: Código OTP inválido
              value:
                type: https://errors.internet-cafe.example/otp-invalid
                title: Código inválido
                status: 400
                code: OTP_INVALID
                detail: El código de verificación no es válido.
                instance: /api/v1/auth/verify-email
    Unauthorized:
      description: 'No autorizado: token ausente o vencido, o firma/credencial del equipo inválida.'
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/ProblemDetail'
          examples:
            credenciales_invalidas:
              summary: Credenciales de acceso inválidas
              value:
                type: https://errors.internet-cafe.example/auth-invalid-credentials
                title: Credenciales incorrectas
                status: 401
                code: AUTH_INVALID_CREDENTIALS
                detail: El correo o la contraseña no son correctos.
                instance: /api/v1/auth/login
            firma_equipo_invalida:
              summary: Firma RFC 9421 del equipo ausente o inválida
              value:
                type: https://errors.internet-cafe.example/machine-signature-invalid
                title: Firma del equipo inválida
                status: 401
                code: MACHINE_SIGNATURE_INVALID
                detail: La firma de la petición falta, no es válida o está repetida.
                instance: /api/v1/machine/heartbeat
    Forbidden:
      description: 'Acceso prohibido: sin permisos, o equipo deshabilitado.'
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/ProblemDetail'
          examples:
            sin_permisos:
              summary: Rol insuficiente o acceso denegado
              value:
                type: https://errors.internet-cafe.example/forbidden
                title: Acceso denegado
                status: 403
                code: FORBIDDEN
                detail: No tienes permisos para este recurso.
                instance: /api/v1/admin/labs
    NotFound:
      description: Recurso no encontrado.
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/ProblemDetail'
          examples:
            no_encontrado:
              summary: Recurso inexistente
              value:
                type: https://errors.internet-cafe.example/challenge-not-found
                title: Código QR inválido
                status: 404
                code: CHALLENGE_NOT_FOUND
                detail: Escanea el código QR del equipo.
                instance: /api/v1/scan/preview
    Conflict:
      description: Conflicto con el estado actual del recurso.
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/ProblemDetail'
          examples:
            equipo_ocupado:
              summary: Equipo con sesión activa
              value:
                type: https://errors.internet-cafe.example/machine-busy
                title: Equipo ocupado
                status: 409
                code: MACHINE_BUSY
                detail: El equipo ya tiene una sesión activa. Ciérrala y reintenta.
                instance: /api/v1/scan/claim
    Gone:
      description: Reto QR o código OTP expirado.
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/ProblemDetail'
          examples:
            reto_expirado:
              summary: Reto QR vencido
              value:
                type: https://errors.internet-cafe.example/challenge-expired
                title: El código QR expiró
                status: 410
                code: CHALLENGE_EXPIRED
                detail: Escanea el código nuevo del equipo.
                instance: /api/v1/scan/claim
    ValidationError:
      description: 422 `VALIDATION_ERROR` con `errors[]` (`field` y `message`). Nunca devuelve el valor enviado.
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/ProblemDetail'
          examples:
            error_validacion:
              summary: Campo inválido sin devolver el valor enviado
              value:
                type: https://errors.internet-cafe.example/validation-error
                title: Datos inválidos
                status: 422
                code: VALIDATION_ERROR
                detail: Corrige los campos indicados.
                instance: /api/v1/auth/register
                errors:
                - field: body.password
                  message: String should have at least 10 characters
    Locked:
      description: '423 `AUTH_ACCOUNT_LOCKED`: cuenta bloqueada 15 min tras 5 intentos fallidos (SEC-09).'
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/ProblemDetail'
          examples:
            cuenta_bloqueada:
              summary: Bloqueo temporal por intentos fallidos
              value:
                type: https://errors.internet-cafe.example/auth-account-locked
                title: Cuenta bloqueada temporalmente
                status: 423
                code: AUTH_ACCOUNT_LOCKED
                detail: Demasiados intentos fallidos. Espera 15 minutos.
                instance: /api/v1/auth/login
    TooManyRequests:
      description: '429 `RATE_LIMITED`: demasiadas peticiones por cuenta o por IP (SEC-09). Incluye `Retry-After`.'
      headers:
        Retry-After:
          description: Segundos que hay que esperar.
          schema:
            type: integer
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/ProblemDetail'
          examples:
            limite_superado:
              summary: Límite de peticiones superado
              value:
                type: https://errors.internet-cafe.example/rate-limited
                title: Demasiadas peticiones
                status: 429
                code: RATE_LIMITED
                detail: Espera el tiempo indicado en Retry-After e inténtalo de nuevo.
                instance: /api/v1/auth/login
    ServiceUnavailable:
      description: '503 `INTERNAL_ERROR`: la base de datos no responde.'
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/ProblemDetail'
          examples:
            base_no_disponible:
              summary: Base de datos no disponible
              value:
                type: https://errors.internet-cafe.example/internal-error
                title: Servicio no disponible
                status: 503
                code: INTERNAL_ERROR
                detail: La base de datos no está disponible.
                instance: /readyz
```
