# Internet Café · Registro de Acceso a Equipos por QR

![Java](https://img.shields.io/badge/Java-21%20LTS-ED8B00?style=flat-square&logo=openjdk&logoColor=white)
![JavaFX](https://img.shields.io/badge/JavaFX-21-3D5A80?style=flat-square&logo=java&logoColor=white)
![Vue](https://img.shields.io/badge/Vue-3.5-4FC08D?style=flat-square&logo=vuedotjs&logoColor=white)
![TypeScript](https://img.shields.io/badge/TypeScript-strict-3178C6?style=flat-square&logo=typescript&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=flat-square&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-async-009688?style=flat-square&logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Neon%20%2B%20RLS-336791?style=flat-square&logo=postgresql&logoColor=white)
![Vercel](https://img.shields.io/badge/Web-Vercel-000000?style=flat-square&logo=vercel&logoColor=white)
![Render](https://img.shields.io/badge/API-Render-46E3B7?style=flat-square&logo=render&logoColor=black)
![GitHub Actions](https://img.shields.io/badge/CI%2FCD-GitHub%20Actions-2088FF?style=flat-square&logo=githubactions&logoColor=white)

Sistema que registra **quién usa cada computador de las salas de la universidad, cuándo empieza y cuándo termina su acceso**, sin planillas ni hardware adicional. Cada equipo muestra un **código QR rotativo de un solo uso**; el estudiante lo escanea con su celular, confirma y la API abre la sesión. El equipo nunca declara quién lo usa: **la API es la única fuente de verdad** y fija todas las marcas de tiempo.

> Especificación completa: [`SRS-IC-001`](docs/srs/SRS-registro-acceso-qr.md) (PRD + TRD, ISO/IEC/IEEE 29148:2018) · Backlog: [`backlog-mvp.md`](docs/backlog/backlog-mvp.md) · Manuales: [`docs/manuales/`](docs/manuales/README.md)

---

## Contenido

- [Vista previa](#vista-previa)
- [Componentes](#componentes)
- [Arquitectura](#arquitectura)
- [Flujo principal: del QR a la sesión](#flujo-principal-del-qr-a-la-sesión)
- [Ciclo de vida de la sesión](#ciclo-de-vida-de-la-sesión)
- [Modelo de datos](#modelo-de-datos)
- [Decisiones técnicas](#decisiones-técnicas)
- [Repositorio](#repositorio)
- [Inicio rápido](#inicio-rápido)
- [Configuración](#configuración)
- [Pruebas y calidad](#pruebas-y-calidad)
- [Entornos y despliegue](#entornos-y-despliegue)
- [Documentación](#documentación)
- [Equipo y contribución](#equipo-y-contribución)

---

## Vista previa

| Web · inicio de sesión | Web · confirmar acceso | Escritorio · modo kiosco |
|:---:|:---:|:---:|
| ![Inicio de sesión](docs/mockups/login-claro.png) | ![Confirmar acceso](docs/mockups/confirmar-acceso-claro.png) | ![Modo kiosco](docs/mockups/escritorio-kiosco-claro.png) |

---

## Componentes

| Componente | Tecnología | Responsabilidad | Despliegue | Guía |
|---|---|---|---|---|
| **Escritorio** | Java 21, JavaFX 21, ZXing, `java.net.http` | Identidad criptográfica del equipo, QR rotativo, long-poll, tablero, latidos, modos pasivo y kiosco | Instalador `.msi` (jlink + jpackage) en cada PC | [`desktop/README.md`](desktop/README.md) |
| **Web** | Vue 3, TypeScript, Pinia, Vue Router, PrimeVue | Cuentas, escaneo y confirmación del QR, historial y panel de administración | Vercel (estático) con rewrite de `/api/*` | [`frontend/README.md`](frontend/README.md) |
| **API** | Python 3.12, FastAPI, SQLAlchemy 2 async, asyncpg, Alembic | Autenticación, retos QR, sesiones, administración, outbox de correo y tareas periódicas | Render, 1 instancia, 1 worker | [`Backend/README.md`](Backend/README.md) |
| **Base de datos** | PostgreSQL (Neon) | Persistencia, restricciones de integridad, roles por actor y RLS | Neon | [`Backend/db/README.md`](Backend/db/README.md) |
| **Correo** | Resend | OTP de verificación y recuperación, avisos de cambio de contraseña | SaaS | — |

---

## Arquitectura

```mermaid
flowchart TB
  subgraph Clientes
    PC["Aplicación de escritorio<br/>Java 21 + JavaFX<br/>PC del laboratorio"]
    WEB["Aplicación web<br/>Vue 3 SPA<br/>celular o navegador"]
  end
  subgraph Vercel
    CDN["CDN + rewrite /api/*"]
  end
  subgraph Render
    API["API FastAPI<br/>1 instancia, 1 worker"]
  end
  DB[("Neon PostgreSQL<br/>roles por actor + RLS")]
  MAIL["Resend<br/>correo transaccional"]
  PING["Pinger externo<br/>GET /healthz"]
  CI["GitHub Actions<br/>CI, migraciones, release"]
  WEB -- "HTTPS, mismo origen" --> CDN
  CDN -- "HTTPS" --> API
  PC -- "HTTPS TLS 1.3<br/>firmas RFC 9421" --> API
  API -- "TLS, 4 roles de servicio" --> DB
  API -- "HTTPS, API key de solo envío" --> MAIL
  PING -- "cada 10 min" --> API
  CI -- "rol migrador" --> DB
  CI -- "deploy hook" --> API
```

<sub>Vista de componentes y comunicaciones (SRS §7.1, figura 1).</sub>

- La web y la API comparten origen gracias al rewrite de Vercel: sin CORS ni cookies de terceros.
- Cada petición del equipo va **firmada (RFC 9421)** con una clave ECDSA P-256 no exportable generada durante el enrolamiento.
- La API se conecta a la base con un **rol por actor** (web, equipo, administración, tareas) y políticas RLS; las migraciones usan un rol aparte, solo desde CI.

---

## Flujo principal: del QR a la sesión

```mermaid
sequenceDiagram
  autonumber
  participant PC as Escritorio (PC)
  participant API as API
  participant DB as Base de datos
  participant W as Web (celular)
  PC->>API: POST /machine/challenges (firmado)
  API->>DB: Cierra sesión huérfana del equipo e inserta reto (hash, 60 s)
  API-->>PC: 201 qr_url con el token en el fragmento
  PC->>API: GET /machine/challenges/wait?timeout=25 (long-poll)
  Note over PC,API: El PC renueva el QR cada 45 s sin cerrar la espera
  W->>W: Escanea el QR y abre /s#token
  W->>API: POST /auth/refresh (si no hay token en memoria)
  API-->>W: 200 access token
  W->>API: POST /scan/preview con el token
  API-->>W: 200 equipo, sala y sesión activa si existe
  W->>API: POST /scan/claim con el token
  API->>DB: Transacción: aprueba el reto, cierra la sesión previa, crea la sesión
  API-->>W: 201 sesión creada
  API-->>PC: 200 approved con los datos de la sesión
  loop Cada 60 s
    PC->>API: POST /machine/heartbeat
    API-->>PC: 200 session_status
  end
  PC->>API: POST /machine/sessions/current/end
  API-->>PC: 200 sesión cerrada
```

<sub>Flujo entre el equipo, la API y la aplicación web (SRS §8.1, figura 2).</sub>

El token del QR viaja en el **fragmento** de la URL (nunca llega a logs de servidores intermedios), vence a los 60 s y solo puede aprobarse una vez. La confirmación es una única transacción con `SELECT … FOR UPDATE`; tras el `COMMIT` la API despierta el long-poll del equipo, que muestra el tablero en menos de un segundo.

<details>
<summary><b>Enrolamiento de un equipo</b> (SRS §8.4)</summary>

```mermaid
sequenceDiagram
  autonumber
  actor A as Administrador
  participant W as Web (panel)
  participant API as API
  actor T as Personal de TI
  participant PC as Escritorio (PC)
  A->>W: Crea el equipo (código, sala, modo)
  W->>API: POST /admin/machines
  W->>API: POST /admin/machines/{id}/enrollment-codes
  API-->>W: Código de un solo uso, visible una vez, vence en 24 h
  A-->>T: Entrega el código
  T->>PC: Instala la aplicación e ingresa el código
  PC->>PC: Genera un par ECDSA P-256 no exportable en el almacén de Windows
  PC->>API: POST /machine/enroll (código, JWK público, prueba de posesión)
  API->>API: Valida el código, verifica la firma y calcula la huella RFC 7638
  API-->>PC: 201 equipo activo (código, sala, modo)
```

</details>

<details>
<summary><b>Inicio de sesión y renovación de tokens</b> (SRS §8.6)</summary>

```mermaid
sequenceDiagram
  autonumber
  participant W as Web
  participant API as API
  participant DB as Base de datos
  W->>API: POST /auth/login (correo, contraseña)
  API->>DB: Busca por blind index y verifica Argon2id
  API->>DB: Crea el refresh token (familia nueva)
  API-->>W: 200 access token de 10 min y cookie HttpOnly de refresh de 7 días
  Note over W: El access token vive solo en la memoria de la pestaña
  W->>API: Petición con Authorization Bearer
  API-->>W: 401 AUTH_TOKEN_EXPIRED tras 10 min
  W->>API: POST /auth/refresh (cookie, coordinado con Web Locks)
  API->>DB: Revoca el refresh usado y emite uno nuevo de la misma familia
  API-->>W: 200 nuevo access token y nueva cookie
  Note over API,DB: Un refresh ya rotado fuera de la gracia de 10 s revoca toda la familia
```

</details>

---

## Ciclo de vida de la sesión

<table>
<tr>
<td width="50%" valign="top">

**Reto QR** (SRS §8.2)

```mermaid
stateDiagram-v2
  [*] --> pending: El equipo solicita un reto
  pending --> approved: Claim válido
  pending --> expired: 60 s sin uso
  pending --> cancelled: Otro QR aprobado o equipo deshabilitado
  approved --> [*]
  expired --> [*]
  cancelled --> [*]
```

</td>
<td width="50%" valign="top">

**Sesión de acceso** (SRS §8.3)

```mermaid
stateDiagram-v2
  [*] --> activa: Claim aprobado
  activa --> activa: Latido cada 60 s
  activa --> cerrada: Cierre desde el equipo o la web
  activa --> cerrada: Nuevo acceso del estudiante
  activa --> cerrada: 3 min sin latido
  activa --> cerrada: Cierre forzado o apagado
  cerrada --> [*]
```

</td>
</tr>
</table>

| Motivo de cierre (`end_reason`) | Origen | El equipo se entera |
|---|---|---|
| `user_logout_pc` | Estudiante en el equipo | Inmediato |
| `user_logout_web` | Estudiante en la web | Próximo latido (≤ 60 s) |
| `superseded` | Nuevo acceso del estudiante en otro equipo o nuevo reto del mismo equipo | Próximo latido |
| `admin_forced` | Administrador | Próximo latido |
| `machine_shutdown` | Apagado ordenado del equipo | — |
| `heartbeat_timeout` | Tarea periódica de la API (3 min sin latido) | — |

---

## Modelo de datos

```mermaid
erDiagram
  LABS ||--o{ MACHINES : contiene
  MACHINES ||--o{ ENROLLMENT_CODES : "se enrola con"
  MACHINES ||--o{ LOGIN_CHALLENGES : muestra
  MACHINES ||--o{ ACCESS_SESSIONS : aloja
  USERS ||--o{ ACCESS_SESSIONS : inicia
  USERS |o--o{ LOGIN_CHALLENGES : aprueba
  USERS ||--o{ ENROLLMENT_CODES : genera
  LOGIN_CHALLENGES ||--o| ACCESS_SESSIONS : origina
  LABS {
    uuid id PK
    varchar name UK
  }
  MACHINES {
    uuid id PK
    uuid lab_id FK
    varchar code UK
    machine_status status
    machine_mode mode
    varchar key_thumbprint UK
  }
  ENROLLMENT_CODES {
    uuid id PK
    uuid machine_id FK
    uuid created_by FK
    bytea code_hash UK
  }
  LOGIN_CHALLENGES {
    uuid id PK
    uuid machine_id FK
    uuid approved_by FK
    bytea token_hash UK
    challenge_status status
  }
  ACCESS_SESSIONS {
    uuid id PK
    uuid user_id FK
    uuid machine_id FK
    uuid challenge_id FK
    timestamptz started_at
    timestamptz ended_at
    session_end_reason end_reason
  }
  USERS {
    uuid id PK
    bytea email_bidx UK
    user_role role
    user_status status
  }
```

<sub>Núcleo de acceso (SRS §11.1, figura 8). Identidad y soporte (`email_codes`, `refresh_tokens`, `email_outbox`, `audit_log`) en la figura 9 del SRS.</sub>

- Claves primarias **UUIDv7** generadas por la aplicación; nunca se exponen enteros secuenciales.
- Datos personales **cifrados con AES-256-GCM** (`_ct`) y búsquedas exactas por **blind index HMAC-SHA256** (`_bidx`); secretos guardados solo como hash (`_hash`).
- Todas las fechas en `timestamptz` UTC; todas las tablas en el esquema `app`.

---

## Decisiones técnicas

| Qué hace | Decisión técnica |
|---|---|
| QR de un solo uso con confirmación del estudiante | Un QR estático se fotografía y reutiliza; el reto es efímero (60 s) y de un solo uso, siguiendo el patrón de RFC 8628 |
| Equipo autenticado por firma por petición (RFC 9421) | Un token bearer robado sirve desde cualquier lugar; la firma cubre método, URL y cuerpo, y la clave privada no sale del equipo |
| Long-poll por equipo | Aviso inmediato con pocas peticiones y sin la complejidad de conexiones WebSocket persistentes |
| Mismo origen mediante rewrite de Vercel | Safari bloquea cookies de terceros; el mismo origen evita CORS y facilita la protección CSRF |
| Access token en memoria + refresh en cookie `HttpOnly` con rotación por familias | El JWT nunca toca `localStorage`; la reutilización de un refresh rotado revoca toda la familia |
| Contract-first con OpenAPI | Web, escritorio y API se desarrollan en paralelo contra el mismo [`openapi.yaml`](Backend/openapi.yaml) y [vectores de firma](contracts/test-vectors/README.md) |
| Roles de base de datos por actor + RLS | Un fallo o una inyección queda contenido al ámbito de un actor |
| Outbox transaccional para el correo | Ningún correo se pierde por fallos del proveedor o reinicios de la instancia |
| Errores RFC 9457 (`application/problem+json`) | Formato uniforme, sin credenciales, tokens ni trazas en las respuestas |
| Una sola instancia de API | Suficiente para el piloto (≤ 300 equipos) y habilita estado en memoria; escalar requiere `LISTEN/NOTIFY` o Redis |
| Pinger externo a `/healthz` | Evita la suspensión de Render Free y monitorea disponibilidad; `/healthz` no consulta la base para no gastar cómputo de Neon |

El razonamiento completo y las alternativas descartadas están en el [SRS §7.3](docs/srs/SRS-registro-acceso-qr.md#73-decisiones-de-arquitectura).

---

## Repositorio

```text
internet-cafe/
├── Backend/                 # API FastAPI
│   ├── app/                 #   main, config, crypto, jwt, models, routers/, security/, services/
│   ├── alembic/             #   migraciones
│   ├── db/                  #   roles de despliegue y configuración de Neon
│   ├── tests/               #   pytest: unitarias + integración con PostgreSQL
│   ├── tools/               #   generación de llaves y CLI de administración
│   ├── contrato.md          #   contrato de la API (v0.2.1)
│   └── openapi.yaml         #   especificación OpenAPI
├── frontend/                # Aplicación web Vue 3 + Vite
│   ├── src/                 #   views, components, stores, services, api (cliente tipado)
│   └── e2e/                 #   pruebas Playwright
├── desktop/                 # Aplicación de escritorio Java 21 + JavaFX
│   ├── src/main/java/       #   identity/, qr/, screens/, contract/, modos kiosco y pasivo
│   └── packaging/           #   recursos del .msi y scripts de arranque en Windows
├── contracts/test-vectors/  # Vectores de firma RFC 9421 compartidos entre API y escritorio
├── docs/
│   ├── srs/                 #   especificación de requisitos (SRS-IC-001)
│   ├── backlog/             #   backlog del MVP y revisiones
│   ├── manuales/            #   manuales del estudiante, administrador y TI
│   ├── mockups/             #   diseños de la web y del escritorio (claro y oscuro)
│   ├── ops/                 #   despliegue, producción, runbook, release del .msi
│   └── qa/                  #   plan de aceptación, pre-aceptación y pruebas de carga
├── .github/workflows/       # ci, deploy-dev, deploy-prod, dev-seed, dev-reset, release-msi
├── docker-compose.yml       # PostgreSQL + migraciones + API en local
└── render.yaml              # Blueprint de Render (dev); render.prod.yaml para producción
```

---

## Inicio rápido

### Requisitos

| Herramienta | Versión | Para |
|---|---|---|
| Python | 3.12 | API |
| PostgreSQL | 15 o superior (o Docker) | Base de datos local |
| Node.js | `^22.18.0` o `>=24.12.0` | Web |
| JDK | 21 (con `jlink` y `jpackage`) | Escritorio |
| Windows 10/11 | — | Funciones del escritorio (DPAPI, kiosco, `.msi`) |

### 1. API

```powershell
cd Backend
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
Copy-Item .env.example .env
python -m pip install -r requirements.txt
python -m tools.generate_keys          # llaves locales; copia los valores a .env
python -m alembic upgrade head
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Swagger UI queda en <http://localhost:8000/docs>; `GET /healthz` y `GET /readyz` deben responder `200`. Con Docker, `docker compose up` levanta PostgreSQL, aplica las migraciones y arranca la API (requiere `Backend/.env` con las llaves). Detalle en [`Backend/README.md`](Backend/README.md).

### 2. Web

```powershell
cd frontend
npm ci
"VITE_API_URL=http://localhost:8000" | Out-File -Encoding utf8 .env.local
npm run dev                            # http://localhost:5173
```

### 3. Escritorio

```powershell
cd desktop
.\gradlew.bat run -Pdev                # modo pasivo, apunta a http://localhost:8000
.\gradlew.bat run -Pdev -Pkiosk        # modo kiosco
.\gradlew.bat mockApi                  # API simulada si no tienes el backend
```

---

## Configuración

Ningún secreto se versiona: el repositorio solo contiene `.env.example` y los valores reales viven en los entornos de Render, Vercel y GitHub.

| Variable | Componente | Descripción |
|---|---|---|
| `DATABASE_URL` / `DATABASE_URL_*` | API | Conexión a PostgreSQL (una por rol de servicio en despliegue) |
| `DATA_ENC_KEYS` | API | Anillo versionado de llaves AES-256-GCM para datos personales |
| `BLIND_INDEX_KEY` | API | Llave HMAC de los blind indexes |
| `JWT_PRIVATE_KEY`, `JWT_PUBLIC_KEY` | API | Llaves ES256 de los access tokens |
| `RESEND_API_KEY`, `EMAIL_FROM` | API | Envío de correo |
| `FRONTEND_BASE_URL` | API | Base de la URL codificada en el QR |
| `ALLOWED_EMAIL_DOMAINS`, `REQUIRE_EMAIL_VERIFICATION` | API | Dominios institucionales y verificación por correo |
| `VITE_API_URL` | Web | Origen de la API en local; en Vercel se omite para usar el mismo origen |
| `API_BASE_URL` | Escritorio | Origen de la API (por defecto `http://localhost:8000`) |
| `DATABASE_URL_MIGRATOR`, `RENDER_DEPLOY_HOOK` | CI | Migraciones y despliegue (solo GitHub Actions) |

**Escritorio.** El cliente lee `API_BASE_URL` del entorno de ejecución, de modo que cada perfil (desarrollo, staging o producción) usa su propia API sin recompilar. Se indica solo el origen, sin consulta ni fragmento: el cliente añade `/api/v1` para los endpoints del contrato y usa `/healthz` para la comprobación de salud. Por compatibilidad, la propiedad JVM `api.base.url` tiene prioridad sobre `API_BASE_URL`.

La lista completa está en el [SRS §13.3](docs/srs/SRS-registro-acceso-qr.md#133-configuración-y-secretos) y en cada `.env.example`.

---

## Pruebas y calidad

| Componente | Comandos | Herramientas |
|---|---|---|
| API | `python -m pytest` · `ruff check .` | pytest (unitarias + integración con PostgreSQL y roles), Ruff, pip-audit, Alembic con una sola cabeza |
| Web | `npm run lint` · `npm run type-check` · `npm test` · `npm run test:e2e` | ESLint 9, Prettier, vue-tsc, Vitest, Playwright |
| Escritorio | `.\gradlew.bat check` | JUnit 5, Spotless (google-java-format), Checkstyle |
| Repositorio | En cada pull request | gitleaks, CI por componente, CODEOWNERS |

Los manuales también se prueban: [`test_manuales.py`](Backend/tests/unit/test_manuales.py) verifica que cada texto citado exista en la web o en el escritorio, que los enlaces funcionen y que los códigos de error coincidan con la API.

---

## Entornos y despliegue

| Entorno | Web | API | Base de datos | Disparador |
|---|---|---|---|---|
| Local | Vite | Uvicorn | PostgreSQL local o Docker | — |
| Pull request | Preview de Vercel | Pruebas en CI | PostgreSQL de CI | Cada PR (`ci`) |
| Dev | Vercel | Render | Neon `internet-cafe-dev` | Push a `main` (`deploy-dev`) |
| Producción | Vercel | Render + pinger | Neon producción | Etiqueta `v*` (`deploy-prod`) |

El instalador `.msi` del escritorio se construye en `windows-latest` y se publica en GitHub Releases con cada etiqueta `v*` (`release-msi`). Guías: [despliegue en dev](docs/ops/despliegue-dev.md) · [producción](docs/ops/produccion.md) · [release del .msi](docs/ops/release-msi.md) · [runbook](docs/ops/runbook.md).

---

## Documentación

| Documento | Para quién |
|---|---|
| [SRS-IC-001](docs/srs/SRS-registro-acceso-qr.md) | Requisitos de producto y técnicos, arquitectura, API, datos y seguridad |
| [Contrato de la API](Backend/contrato.md) · [OpenAPI](Backend/openapi.yaml) | Desarrolladores de web y escritorio |
| [Manual del estudiante](docs/manuales/manual-estudiante.md) | Estudiantes |
| [Manual del administrador](docs/manuales/manual-administrador.md) | Administradores (panel web y CLI) |
| [Manual de TI](docs/manuales/manual-ti.md) | Personal que instala y enrola los equipos |
| [Runbook](docs/ops/runbook.md) · [Verificación del kiosco](docs/ops/verificacion-windows-kiosco.md) | Operación |
| [Plan de aceptación](docs/qa/plan-aceptacion.md) · [Pre-aceptación en dev](docs/qa/pre-aceptacion-dev.md) · [Carga](docs/qa/reporte-carga-dev.md) | Testing y aceptación |
| [Backlog del MVP](docs/backlog/backlog-mvp.md) | Planeación por sprints |

---

## Equipo y contribución

Proyecto desarrollado por la organización [`internet-cafe-org`](https://github.com/internet-cafe-org) con equipos de Backend, UI, Desktop, Seguridad, Testing, PO y Scrum Master.

- Ramas `feature/<área>/<ID>-<descripción>` hacia `develop`; `develop` se integra en `main` para desplegar.
- Commits con [Conventional Commits](https://www.conventionalcommits.org/es/) y el ID de la tarea, por ejemplo `docs(manuales): … [SM-02]`.
- Cada pull request necesita la CI en verde y la aprobación de un líder ([`CODEOWNERS`](.github/CODEOWNERS)).
- No se versionan secretos ni se reescribe el historial de ramas compartidas.
