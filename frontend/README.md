# Internet Café — Aplicación Web (Frontend)

Aplicación web *single-page* (SPA) del **Sistema de Registro de Acceso a Equipos por QR (Internet Café)**, construida con Vue 3, Vite y TypeScript.

> Referencia principal: [`docs/srs/SRS-registro-acceso-qr.md`](../docs/srs/SRS-registro-acceso-qr.md) (`SRS-IC-001`) y [`docs/backlog/backlog-mvp.md`](../docs/backlog/backlog-mvp.md).

---

## 1. Descripción del proyecto

**Internet Café** es un sistema orientado a registrar quién utiliza cada computador de las salas de cómputo de la universidad, en qué momento inicia el acceso y cuándo finaliza, sin depender de planillas manuales ni controles en papel que resultan lentos, fáciles de omitir y difíciles de auditar.

La plataforma está compuesta por tres aplicaciones:

1. **Aplicación de escritorio** ([`desktop/`](../desktop/)): instalada en los PCs de las salas; gestiona la identidad criptográfica del equipo, muestra el código QR rotativo y presenta el tablero de sesión activa.
2. **Aplicación web** (`frontend/`): portal *mobile-first* en español para que estudiantes y administradores operen el sistema desde el navegador.
3. **API REST** ([`Backend/`](../Backend/)): servicio FastAPI con PostgreSQL que actúa como única fuente de verdad de identidades, equipos y sesiones de acceso.

### Propósito de la aplicación web

- Permitir que el **estudiante** cree su cuenta, verifique su correo o recupere su contraseña (cuando el backend tenga el envío habilitado), inicie sesión, escanee el código QR del computador (con la cámara nativa del celular o desde el escáner integrado en la web), confirme el inicio de su acceso, consulte o cierre su sesión activa y revise su historial.
- Permitir que el **administrador** gestione salas, equipos y usuarios, genere códigos de enrolamiento, cambie el modo de operación (`passive` o `kiosk`), consulte accesos filtrados, fuerce el cierre de sesiones activas y exporte reportes en CSV.

---

## 2. Características principales (estado real)

### Implementadas en el frontend

- **Autenticación, verificación y recuperación de cuenta:**
  - **Inicio de sesión** (`W-01`, `/login`): autenticación con correo institucional y contraseña, manejo de bloqueo temporal (`HTTP 423`, 15 min), mensajes genéricos que no revelan si la cuenta existe y enlaces a registro y recuperación de contraseña.
  - **Registro de estudiante** (`W-02`, `/register`): nombre completo, código estudiantil, correo institucional (con validación opcional de dominios vía `VITE_ALLOWED_EMAIL_DOMAINS`), contraseña de 10 a 128 caracteres y aceptación explícita del tratamiento de datos. Según `VITE_REQUIRE_EMAIL_VERIFICATION`, tras un registro exitoso (`HTTP 202`) redirige a `/verify-email` (`true`) o inicia sesión automáticamente (vacío o `false`, comportamiento por defecto del MVP).
  - **Verificar correo** (`W-03`, `/verify-email` · HU-24): valida el código OTP de 6 dígitos (`POST /api/v1/auth/verify-email`) y permite reenviarlo (`POST /api/v1/auth/resend-code`) con temporizador de espera de 60 s (`useCooldown`). El correo pendiente viaja únicamente en memoria ([`src/services/pendingVerification.ts`](./src/services/pendingVerification.ts)), nunca en la URL ni en almacenamiento del navegador, y las respuestas de reenvío son neutras.
  - **Recuperar contraseña** (`W-04`, `/forgot-password` · HU-24): flujo en dos pasos: solicitud del código OTP (`POST /api/v1/auth/password/forgot`, respuesta neutra 202) y restablecimiento con código y nueva contraseña (`POST /api/v1/auth/password/reset`).
  - **Redirección post-login** (`/redirigiendo`): tras iniciar sesión, retoma el flujo de confirmación si existía un token QR pendiente en memoria; en caso contrario redirige al inicio de estudiante (`/`) o al listado de equipos (`/admin/machines`).
  - **Seguridad de tokens:** el `access_token` JWT vive exclusivamente en memoria privada dentro de [`src/api/client.ts`](./src/api/client.ts) (nunca en `localStorage`, `sessionStorage` ni Pinia). El store [`src/stores/session.ts`](./src/stores/session.ts) solo conserva `fullName` y `role`.
  - **Renovación transparente y recuperación al recargar:** al iniciar la app (`restoreSession()` en [`src/main.ts`](./src/main.ts)), solicita un nuevo `access_token` mediante `POST /api/v1/auth/refresh` usando la cookie `HttpOnly` `__Secure-rt`. Las renovaciones concurrentes entre pestañas se coordinan con la `Web Locks API` (`navigator.locks`).

- **Flujo QR y vinculación:**
  - **Escáner QR integrado** (`W-06`, `/scan`): basado en `vue-qrcode-reader` y `zxing-wasm` servido desde el propio dominio ([`src/services/zxing.ts`](./src/services/zxing.ts)), con manejo de permisos de cámara, detección de contexto seguro (HTTPS) y validación estricta en [`src/utils/qrUrl.ts`](./src/utils/qrUrl.ts) (solo acepta URLs del mismo origen con ruta `/s` y token en el fragmento).
  - **Confirmación de acceso** (`W-07`, `/s`): lee el token desde `/s#token`, limpia inmediatamente el fragmento de la URL, conserva el token en memoria si el estudiante debe iniciar sesión primero ([`src/services/pendingScan.ts`](./src/services/pendingScan.ts)), consulta la vista previa sin consumir el reto (`POST /api/v1/scan/preview`), advierte si hay una sesión activa en otro equipo, crea el acceso al confirmar (`POST /api/v1/scan/claim`) y muestra mensajes accionables según el error (`CHALLENGE_EXPIRED`, `CHALLENGE_ALREADY_USED`, `CHALLENGE_NOT_FOUND`, `MACHINE_DISABLED`, `MACHINE_BUSY`).

- **Portal del estudiante:**
  - **Inicio** (`W-05`, `/`): muestra la sesión activa con el botón **Terminar acceso** (`POST /api/v1/me/sessions/{id}/end`), acceso al escáner/instrucciones y los últimos 3 accesos.
  - **Historial** (`W-08`, `/history`): listado paginado de sesiones propias (20 elementos por carga).
  - **Perfil** (`W-09`, `/profile`): visualización de datos con código estudiantil enmascarado por la API, cambio de contraseña (`PATCH /api/v1/me/password`) y cierre de sesión web (`POST /api/v1/auth/logout`).

- **Panel de administración (rol `admin`):**
  - **Salas** (`W-10`, `/admin/labs`): listado, creación y edición de salas.
  - **Equipos** (`W-10`, `/admin/machines`) y **Detalle de equipo** (`W-11`, `/admin/machines/:id`): listado y filtros por sala/estado, indicador de conexión en línea (último contacto ≤ 2 min), creación de equipos, edición de sala y modo (`passive` / `kiosk`), habilitar/deshabilitar, generación de código de enrolamiento de un solo uso (mostrado una única vez) y revocación de clave.
  - **Accesos** (`W-12`, `/admin/sessions`): consulta paginada con filtros por sala, código de equipo, estado (`active` / `ended`) y rango de fechas, filtro local por nombre/código enmascarado en la página cargada, cierre forzado de sesiones activas (`POST /api/v1/admin/sessions/{id}/end`) y exportación a CSV (`GET /api/v1/admin/sessions/export`).
  - **Usuarios** (`W-13`, `/admin/users` · HU-26): listado paginado de 20 en 20, búsqueda exacta por correo institucional o código estudiantil (`GET /api/v1/admin/users`), bloqueo y desbloqueo de cuentas con confirmación (`RN-12`: revoca sesiones web y cierra acceso activo), activación manual de cuentas pendientes (`RF-AUT-04`) y cambio de rol (`PATCH /api/v1/admin/users/{id}`), impidiendo que un administrador se bloquee o se quite su propio rol.

- **Transversal:**
  - Layout con navegación por rol, soporte de tema claro/oscuro, diseño *mobile-first* desde `360 px` e interfaz en español ([`src/components/layout/AppLayout.vue`](./src/components/layout/AppLayout.vue)).
  - Títulos de documento por ruta (`document.title` actualizado en `router.afterEach` según WCAG 2.4.2).
  - Página de ruta no encontrada (`404`, [`src/views/NotFoundView.vue`](./src/views/NotFoundView.vue)).

### Diferencias conocidas frente al SRS y notas técnicas

En coherencia con el estado real del código y [`docs/backlog/backlog-mvp.md`](../docs/backlog/backlog-mvp.md):

- **Activación de verificación por correo (HU-24):** aunque las pantallas `W-03` (`/verify-email`) y `W-04` (`/forgot-password`) ya están implementadas en el frontend, el flujo por defecto del MVP opera con `REQUIRE_EMAIL_VERIFICATION=false` (`VITE_REQUIRE_EMAIL_VERIFICATION` vacío o `false`) mientras la API no tenga habilitado el envío por correo; en ese modo, el registro activa e inicia la sesión automáticamente.
- **Paginación en `/me/sessions`, `/admin/sessions` y `/admin/users`:** el SRS (§5.5 y §10.1) describe paginación por cursor (`next_cursor`), mientras que el contrato implementado (`Backend/openapi.yaml` v0.2.1) y los servicios del frontend utilizan paginación por `limit` y `offset`.
- **Filtro por estudiante en `/admin/sessions`:** el esquema actual de `GET /api/v1/admin/sessions` no recibe parámetro de consulta `student`, por lo que `SessionsView.vue` filtra localmente los resultados de la página cargada; en cambio, `buildExportSessionsUrl` sí adjunta `student` en la petición de exportación CSV.
- **Cliente HTTP en servicios tempranos:** `src/services/auth.ts` y `src/services/scan.ts` realizan llamadas con `fetch` relativo a `/api/v1/...`, mientras que el resto de servicios utilizan el cliente tipado `api` (`src/api/client.ts`) que lee `VITE_API_URL`.

---

## 3. Tecnologías utilizadas

Verificadas en [`package.json`](./package.json):

| Categoría | Tecnologías y versiones |
|---|---|
| Framework y lenguaje | Vue `^3.5.42`, TypeScript `~6.0.0` |
| Bundler y dev server | Vite `^8.2.2`, `@vitejs/plugin-vue` `^6.0.8`, `vite-plugin-vue-devtools` `^8.2.1` |
| Enrutamiento y estado | Vue Router `^4.5.6`, Pinia `^4.0.3` |
| UI e iconos | PrimeVue `4.5.5`, `@primeuix/themes` `^3.1.0` (Aura), `primeicons` `^8.0.2` |
| Lector QR | `vue-qrcode-reader` `^5.7.3`, `zxing-wasm` `1.1.3` |
| Contrato y cliente HTTP | `openapi-fetch` `^0.17.0`, `openapi-typescript` `^7.13.0` |
| Pruebas y mocks | Vitest `^4.1.11`, `@vitest/coverage-v8` `^4.1.12`, `@vue/test-utils` `^2.5.0`, `jsdom` `^30.0.1`, `msw` `^2.15.0`, `@playwright/test` `^1.65.1` |
| Linting, tipos y formato | ESLint `^10.10.0` (`eslint-plugin-vue`, `@vue/eslint-config-typescript`, `eslint-plugin-vuejs-accessibility`, `@vitest/eslint-plugin`, `eslint-config-prettier`), Prettier `3.9.6`, `vue-tsc` `^3.3.11` |
| Gestor de paquetes | `npm` (`package-lock.json`) |

---

## 4. Estructura del proyecto

```text
frontend/
├── e2e/                        # Pruebas E2E con Playwright en viewport móvil de 360 px
│   ├── apoyo.ts                # Helpers y mocks de API vía page.route
│   ├── auth-ui.spec.ts         # Flujos de registro, login y almacenamiento seguro de tokens
│   ├── confirmacion.spec.ts    # Flujo del enlace /s#token y confirmación de acceso
│   ├── guards.spec.ts          # Redirección de rutas privadas sin sesión
│   └── roles.spec.ts           # Control de acceso por rol (student / admin)
├── public/                     # Activos estáticos (favicon.ico y mockServiceWorker.js para MSW)
├── src/
│   ├── api/                    # Cliente HTTP tipado (client.ts) y tipos OpenAPI generados (schema.d.ts)
│   ├── components/             # Componentes compartidos (AuthLayout, AuthField, PlaceholderView)
│   │   └── layout/             # Layout autenticado con navegación por rol y tema (AppLayout.vue)
│   ├── composables/            # Composables reutilizables (useCooldown.ts, useSignIn.ts, useSignOut.ts)
│   ├── errors/                 # Normalización de errores HTTP RFC 9457 (problem-details.ts)
│   ├── mocks/                  # Simulación de API con MSW (browser.ts, server.ts y handlers/)
│   ├── router/                 # Rutas W-01 a W-13, títulos de página y guards por rol (index.ts)
│   ├── services/               # Servicios de dominio, memoria temporal (pendingScan, pendingVerification) y WASM (zxing.ts)
│   ├── stores/                 # Estado de sesión en Pinia: solo nombre y rol (session.ts)
│   ├── utils/                  # Utilidades (dateTime.ts, otpErrors.ts, qrUrl.ts, validation.ts)
│   ├── views/                  # Vistas de autenticación, verificación/recuperación, QR y portal del estudiante
│   │   └── admin/              # Vistas administrativas (salas, equipos, detalle, accesos, usuarios)
│   ├── __tests__/              # Suite de pruebas unitarias y de integración (Vitest + MSW)
│   ├── App.vue                 # Componente raíz y selección de layout según ruta
│   ├── main.ts                 # Arranque de MSW (en dev), Pinia, restoreSession, Router y PrimeVue
│   ├── shims-vue.d.ts          # Declaración de módulos *.vue
│   └── vite-env.d.ts           # Tipos de entorno Vite (ImportMetaEnv)
├── .editorconfig               # Convenciones de editor (UTF-8, LF, 2 espacios, máx. 100 columnas)
├── .env.example                # Plantilla segura de variables de entorno
├── .prettierrc.json            # Configuración de Prettier (sin punto y coma, comillas simples)
├── eslint.config.ts            # Configuración flat de ESLint 10 (Vue, TS, Vitest, accesibilidad)
├── index.html                  # Documento HTML raíz (lang="es")
├── package.json                # Dependencias y scripts npm
├── playwright.config.ts        # Configuración de Playwright (móvil 360x740, vite preview o E2E_BASE_URL)
├── tsconfig*.json              # Configuración TypeScript (app, node, vitest y e2e)
├── vercel.json                 # Rewrite /api/*, fallback SPA, cabeceras CSP e ignoreCommand (dev)
├── vercel.prod.json            # Rewrite /api/* y cabeceras CSP para despliegue de producción
├── vite.config.ts              # Configuración de Vite y alias @ -> src/
└── vitest.config.ts            # Configuración de Vitest (jsdom, MSW, cobertura v8 al 75 %)
```

---

## 5. Requisitos previos

- **Node.js:** `^22.18.0 || >=24.12.0` (según `engines` en [`package.json`](./package.json); el workflow de CI usa Node `22.18`).
- **npm:** incluido con Node.js.
- **Chromium para E2E (opcional):** para ejecutar Playwright en local la primera vez, instalar el navegador con `npx playwright install chromium`.
- **Backend (opcional según el caso de uso):** para probar contra la API real en local, es necesario tener el servicio de [`Backend/`](../Backend/) corriendo en `http://localhost:8000` (ver [`Backend/README.md`](../Backend/README.md) y [`docker-compose.yml`](../docker-compose.yml)). En modo desarrollo sin backend, MSW intercepta parte de las rutas configuradas en `src/mocks/handlers/`.

---

## 6. Instalación y configuración

1. Clonar el repositorio e ingresar al directorio del frontend:

   ```bash
   git clone https://github.com/internet-cafe-org/internet-cafe.git
   cd internet-cafe/frontend
   ```

2. Instalar las dependencias (en entornos de CI usar `npm ci`):

   ```bash
   npm install
   ```

3. Configurar las variables de entorno copiando [`.env.example`](./.env.example) a `.env.local`:

   ```bash
   cp .env.example .env.local
   ```

   Variables disponibles (todas con prefijo `VITE_` son públicas en el bundle del navegador):

   | Variable | Descripción | Ejemplo seguro |
   |---|---|---|
   | `VITE_API_URL` | URL base del backend en desarrollo local. En Vercel **no se define** para usar mismo origen (`''`) con rewrite `/api/*`. | `VITE_API_URL=http://localhost:8000` (o `https://example.com`) |
   | `VITE_ALLOWED_EMAIL_DOMAINS` | Lista separada por comas de dominios institucionales validados en el formulario de registro. Vacío = solo valida el servidor. | `VITE_ALLOWED_EMAIL_DOMAINS=ejemplo.edu.co` |
   | `VITE_SUPPORT_URL` | URL o enlace `mailto:` de soporte mostrado en `/s` si un equipo está deshabilitado. Vacío = oculta el botón. | `VITE_SUPPORT_URL=mailto:soporte@example.edu` |
   | `VITE_REQUIRE_EMAIL_VERIFICATION` | Debe coincidir con `REQUIRE_EMAIL_VERIFICATION` de la API (HU-24). `true` redirige a `/verify-email` tras el registro; vacío o `false` inicia sesión automáticamente como en el MVP. No activar en `true` si la API tiene la verificación apagada. | `VITE_REQUIRE_EMAIL_VERIFICATION=false` |

   > **Seguridad:** `.env.local` y `*.local` están ignorados por [`.gitignore`](./.gitignore). Nunca incluyas tokens, contraseñas ni valores privados en archivos versionados ni en variables `VITE_*`.

---

## 7. Ejecución del proyecto

Todos los comandos se ejecutan dentro de `frontend/`:

| Comando | Descripción |
|---|---|
| `npm run dev` | Inicia el servidor de desarrollo de Vite (por defecto en `http://localhost:5173`). |
| `npm run build` | Ejecuta `vue-tsc --build` y genera el bundle de producción en `dist/`. |
| `npm run preview` | Sirve localmente el contenido compilado de `dist/` para verificación previa. |
| `npm run type-check` | Ejecuta la verificación de tipos con `vue-tsc --build`. |
| `npm run lint` | Ejecuta ESLint (`--max-warnings 0`), incluyendo reglas de TypeScript y accesibilidad. |
| `npm run lint:fix` | Corrige automáticamente los problemas solucionables de ESLint. |
| `npm run format` | Formatea `src/` con Prettier. |
| `npm run format:check` | Verifica formato con Prettier sobre todo `src/` (incluye `src/api/schema.d.ts`). |
| `npx prettier --check "src/**/*" "!src/api/schema.d.ts"` | Verificación exacta de formato usada en CI (excluyendo el archivo generado). |
| `npm test` | Ejecuta la suite unitaria y de integración con Vitest (`vitest run`). |
| `npm run test:cov` | Ejecuta Vitest con reporte de cobertura `v8`. |
| `npm run test:watch` | Ejecuta Vitest en modo observación. |
| `npm run test:e2e` | Ejecuta las pruebas E2E de Playwright (`e2e/`). |
| `npm run gen:api` | Regenera `src/api/schema.d.ts` a partir de `../Backend/openapi.yaml`. |

---

## 8. Conexión con el backend y despliegue

### Comunicación HTTP y manejo de sesión

- El cliente tipado [`src/api/client.ts`](./src/api/client.ts) utiliza `openapi-fetch` con los tipos de [`src/api/schema.d.ts`](./src/api/schema.d.ts) y base `API_BASE_URL` (`import.meta.env.VITE_API_URL ?? ''`, sin `/` final).
- Cada petición autenticada adjunta `Authorization: Bearer <access_token>` desde memoria.
- Las respuestas de error se normalizan como `ApiError` siguiendo RFC 9457 (`application/problem+json`) en [`src/errors/problem-details.ts`](./src/errors/problem-details.ts).
- Cuando una petición recibe `401` con código `AUTH_TOKEN_EXPIRED`, `fetchWithTokenRefresh` ejecuta una renovación contra `/api/v1/auth/refresh` (`credentials: 'include'`) protegida con `Web Locks API` y reintenta la petición original una vez. Si la renovación falla por credenciales inválidas/expiradas, ejecuta el cierre de sesión local y redirige a `/login`.
- **Mocks en desarrollo:** en modo `DEV`, [`src/main.ts`](./src/main.ts) arranca `src/mocks/browser.ts` (`MSW`) con `onUnhandledRequest: 'bypass'` (con `VITE_MOCK_ADMIN=true` activa además los handlers de administración de usuarios en `src/mocks/handlers/adminUsers.ts`). Ten en cuenta que `src/services/auth.ts` y `src/services/scan.ts` usan rutas relativas `/api/v1/...`, y en `vite.config.ts` no hay proxy configurado hacia `:8000` (en despliegue sí opera mediante el rewrite de Vercel).

### Despliegue en Vercel (OPS-04 / OPS-08)

La configuración de Vercel vive en [`vercel.json`](./vercel.json) (entorno dev) y [`vercel.prod.json`](./vercel.prod.json) (producción, desplegada mediante la CLI de Vercel en `.github/workflows/deploy-prod.yml`).

#### Cómo funciona el routing de API

El cliente HTTP no tiene la URL del backend fija en código. En desarrollo local puede usar `VITE_API_URL=http://localhost:8000` (en `.env.local`). En Vercel esa variable no se define, de modo que el cliente apunta al mismo origen (`''`) y el rewrite de Vercel reenvía `/api/*` al backend en Render:

```text
Navegador → https://<app-vercel>/api/v1/...
  → Vercel rewrite (/api/:path*) →
    https://<api-render>.onrender.com/api/v1/...
```

En [`vercel.json`](./vercel.json), las rutas de la SPA se resuelven hacia `/index.html` mediante la regla de fallback `"/((?!api/).*)"` colocada después del rewrite de `/api/:path*`.

#### Configurar el proyecto de dev en Vercel

1. Crear un proyecto en [vercel.com](https://vercel.com) e importar el repositorio `internet-cafe-org/internet-cafe`.
2. En **Build & Development Settings → Root Directory**, indicar `frontend`.
3. Vercel detecta [`vercel.json`](./vercel.json) y aplica rewrites, cabeceras e `ignoreCommand`.
4. **Auto-deploy:** activo para la rama configurada; los PRs generan previews.
5. No definir `VITE_API_URL` en Vercel (solo se usa en desarrollo local si se apunta a otro origen).

#### Previews sin contraseña (PEND-03)

Para permitir que colaboradores revisen los previews sin iniciar sesión en Vercel:

1. Ir a **Vercel Dashboard → proyecto → Settings → Deployment Protection**.
2. En **Vercel Authentication**, desactivar la protección para **Preview** deployments y guardar.

> **Nota:** la propiedad `"public": true` en `vercel.json` **no** configura esto; expone `/_src` (código fuente) y `/_logs` (logs de build), por lo que está prohibida y validada negativamente en [`vercel-rewrite.spec.ts`](./src/__tests__/vercel-rewrite.spec.ts).

#### Ignored Build Step

El campo `ignoreCommand` en [`vercel.json`](./vercel.json) (`git diff --quiet HEAD^ HEAD -- . ':!*.md' ':!docs/'`) evita consumir minutos de build cuando un commit solo modifica archivos `.md` o la carpeta `docs/`.

#### Content Security Policy (CSP)

Las cabeceras de [`vercel.json`](./vercel.json) y [`vercel.prod.json`](./vercel.prod.json) definen:

- `style-src 'self' 'unsafe-inline'` (requerido por los estilos inline inyectados por PrimeVue).
- Directivas restrictivas para el resto (`default-src 'self'`, `script-src 'self'`, `connect-src 'self'`, `img-src 'self' data:`, `font-src 'self'`, `frame-ancestors 'none'`).
- Si en algún entorno o navegador el escáner QR con `zxing-wasm` o futuros Web Workers requiere permisos adicionales en la CSP (como `worker-src 'self'` o `'wasm-unsafe-eval'`), debe probarse en un despliegue preview antes de fusionar y mantenerse sincronizado entre `vercel.json` y `vercel.prod.json`.

---

## 9. Pruebas

### Vitest (unitarias y de integración)

La configuración en [`vitest.config.ts`](./vitest.config.ts) ejecuta las pruebas con `jsdom`, inicializa MSW en [`src/__tests__/setup.ts`](./src/__tests__/setup.ts) (`onUnhandledRequest: 'error'`) e inyecta `VITE_API_URL: 'http://localhost:8000'` para interceptar peticiones de prueba.

| Comando | Descripción |
|---|---|
| `npm test` | Ejecuta toda la suite de Vitest una vez (`vitest run`). |
| `npm run test:watch` | Ejecuta Vitest en modo interactivo/observación. |
| `npm run test:cov` | Ejecuta Vitest con reporte de cobertura `v8` (umbral configurado: `75 %` en líneas, funciones, sentencias y ramas sobre `src/**/*.{ts,vue}`, excluyendo `src/main.ts` y `src/**/__tests__/**`). |

**Cobertura actual en `src/__tests__/` (22 archivos `*.spec.ts`):**

- **Cliente API, sesión y despliegue:** `api.spec.ts`, `session-recovery.spec.ts`, `session.spec.ts`, `vercel-rewrite.spec.ts`.
- **Rutas, componentes base y autenticación:** `router.spec.ts`, `router-titles.spec.ts`, `auth-field.spec.ts`, `auth-views.spec.ts`, `auth-otp-service.spec.ts`, `verification.spec.ts`.
- **Flujo QR y portal del estudiante:** `qr-url.spec.ts`, `scan-view.spec.ts`, `confirm-access.spec.ts`, `home-view.spec.ts`, `history-profile.spec.ts`, `profile-password.spec.ts`, `password-service.spec.ts`.
- **Panel de administración:** `machine-detail.spec.ts`, `admin-sessions.spec.ts`, `admin-users.spec.ts`.
- **Utilidades:** `date-time.spec.ts`, `validation.spec.ts`.

### Pruebas E2E (Playwright)

La primera vez hay que instalar el navegador:

```bash
npx playwright install chromium
```

Según [`playwright.config.ts`](./playwright.config.ts), `npm run test:e2e` compila la web y la sirve en `http://localhost:4173` (`npm run build && npm run preview -- --port 4173 --strictPort`, con `VITE_API_URL=''` y `VITE_ALLOWED_EMAIL_DOMAINS=''`), simulando la API con `page.route` (ver [`e2e/apoyo.ts`](./e2e/apoyo.ts)) sin requerir backend ni datos reales. Cubre registro, login, el enlace `/s#token` con confirmación y los guards por rol en viewport móvil de `360 px` (`e2e/auth-ui.spec.ts`, `e2e/confirmacion.spec.ts`, `e2e/guards.spec.ts` y `e2e/roles.spec.ts`).

Para probar contra una web ya desplegada, define `E2E_BASE_URL` (por ejemplo, la URL de dev); en ese caso no se levanta el servidor local. Si falla una prueba, los resultados quedan en `playwright-report/` y `test-results/` (ambas carpetas están ignoradas en [`.gitignore`](./.gitignore)).

---

## 10. Consideraciones adicionales

- **Flujo de calidad antes de abrir un PR:** ejecutar localmente `npm run lint`, `npx prettier --check "src/**/*" "!src/api/schema.d.ts"`, `npm run type-check` y `npm test` (los mismos checks que exige el job `frontend` de [`.github/workflows/ci.yml`](../.github/workflows/ci.yml) para poner `ci-ok` en verde).
- **Edición del contrato OpenAPI:** no modifiques manualmente `src/api/schema.d.ts`. Cuando cambie `Backend/openapi.yaml`, regenera los tipos ejecutando `npm run gen:api`.
- **Accesibilidad y estilo:** todas las vistas deben mantenerse en español, ser utilizables desde `360 px` de ancho y cumplir las reglas de `eslint-plugin-vuejs-accessibility` sin warnings.
- **Lector QR WASM:** el archivo [`src/services/zxing.ts`](./src/services/zxing.ts) importa el binario `.wasm` desde `node_modules/zxing-wasm`. Si actualizas `vue-qrcode-reader`, verifica y actualiza también la versión exacta fijada de `zxing-wasm` en [`package.json`](./package.json).
- **Seguridad:** no almacenes tokens, códigos OTP ni correos pendientes en Web Storage ni en Pinia, no desactives validaciones de origen/CSP en `vercel.json` sin revisión de Seguridad, y verifica con `git status` / `git diff` que ningún archivo `.env*.local` ni dato personal quede incluido en commits.
