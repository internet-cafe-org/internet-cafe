# Verificación OWASP ASVS, Escaneos de Dependencias y Análisis Dinámico (SEC-12)

**Proyecto:** Registro de Acceso QR · MVP
**Historia:** HU-29 (#53) · **Tarea:** SEC-12 (#89)
**Fecha de evaluación:** 02/12/2026

---

## 1. Resumen ejecutivo

Este informe documenta los resultados de las verificaciones de seguridad aplicadas al repositorio `internet-cafe` para el cierre de la tarea **SEC-12**:

1. **Análisis de composición de software (SCA):** `pip-audit` (Python/FastAPI) y `npm audit` (Node/Frontend) sin vulnerabilidades conocidas en dependencias de producción.
2. **Análisis estático (SAST / CodeQL):** Verificado el estado de *Code scanning* en GitHub Security (`Code scanning is not enabled`).
3. **Verificación de requisitos OWASP ASVS v4.0 (Nivel 1 / Nivel 2 aplicable):** Revisión directa sobre el código fuente del backend (`Backend/app/`).
4. **Análisis dinámico (OWASP ZAP Baseline):** Autorizado por Backend el 04/12/2026 contra dev (baseline pasivo); **pendiente de ejecutar** (sección 4).

---

## 2. Escaneo de dependencias y análisis estático (SAST)

| Herramienta / Escaneo | Ámbito evaluado | Resultado | Fecha | Observaciones |
|---|---|---|---|---|
| `pip-audit -r requirements.txt` | Dependencias Python (Backend FastAPI) | **0 vulnerabilidades conocidas** | 01/12/2026 | Sin paquetes vulnerables en producción. |
| `npm audit --omit=dev` | Dependencias JavaScript de producción | **0 vulnerabilidades** | 02/12/2026 | Ejecutado con `--omit=dev` (solo dependencias de producción). |
| `GitHub CodeQL (Code scanning)` | Análisis estático del repositorio | **No habilitado (0 alertas abiertas)** | 02/12/2026 | Verificado en *GitHub → Security and quality → Code scanning* (`Code scanning is not enabled`). Se recomienda activar el workflow por defecto de CodeQL para Python y JavaScript/TypeScript antes de pasar a producción. |
| `Gitleaks` (CI `ci-ok`) | Detección de secretos en commits | **Activo y en verde** | 02/12/2026 | Ejecutado automáticamente en cada Pull Request. |

---

## 3. Lista de verificación OWASP ASVS v4.0 (Controles aplicables)

### 3.1 Capítulo V2: Autenticación

| ID ASVS | Requisito | Estado | Evidencia en el código (`internet-cafe`) |
|---|---|---|---|
| **V2.1.1 / V2.1.2** | Longitud mínima de contraseña de al menos 8 caracteres (ideal ≥ 10) y soporte de al menos 64 caracteres sin truncamiento. | **Cumple** | `Backend/app/services/passwords.py`: `PASSWORD_MIN_LENGTH = 10` y `PASSWORD_MAX_LENGTH = 128` sin recortes ni restricciones artificiales de caracteres. |
| **V2.2.1** | Controles anti-automatización y bloqueo contra ataques de fuerza bruta y relleno de credenciales. | **Cumple** | Bloqueo temporal de cuenta por 15 minutos tras 5 intentos fallidos (`AUTH_ACCOUNT_LOCKED`, HTTP `423`) y *rate limiting* de 10 req/min por cuenta e IP (`SEC-09`). **Observación:** el límite por cuenta funciona en dev, pero el límite por IP no actúa detrás de Render (defecto documentado en SEC-11, `docs/qa/SEC-11-pruebas-seguridad-dev.md`). |
| **V2.4.1 / V2.4.4** | Almacenamiento seguro de contraseñas mediante funciones resistentes a GPU/ASIC (Argon2id) con parámetros seguros. | **Cumple** | `Backend/app/services/passwords.py`: `PasswordHasher(time_cost=2, memory_cost=19456, parallelism=1, type=Type.ID)` conforme a OWASP. |

### 3.2 Capítulo V3: Gestión de sesiones

| ID ASVS | Requisito | Estado | Evidencia en el código (`internet-cafe`) |
|---|---|---|---|
| **V3.4.1** | Las cookies de sesión utilizan el atributo `Secure` para transmitirse únicamente sobre canales cifrados HTTPS. | **Cumple** | `Backend/app/routers/auth.py` (líneas 216, 231): `secure=settings.cookie_secure`. |
| **V3.4.2** | Las cookies de sesión incluyen el atributo `HttpOnly` para mitigar el robo de sesión vía XSS. | **Cumple** | `Backend/app/routers/auth.py` (líneas 215, 232): `httponly=True`. |
| **V3.4.3** | Las cookies de sesión utilizan el atributo `SameSite` para mitigar ataques CSRF. | **Cumple** | `Backend/app/routers/auth.py` (líneas 217, 233): `samesite="strict"` y validación CSRF adicional en endpoints con cookie (`SEC-03b`). |
| **V3.4.4** | Las cookies de sesión restringen su alcance mediante el atributo `Path` más específico posible. | **Cumple** | `Backend/app/routers/auth.py` (línea 5): cookie acotada a `Path=/api/v1/auth`. |

### 3.3 Capítulo V4 y V13: Control de acceso y autenticación de servicios/APIs

| ID ASVS | Requisito | Estado | Evidencia en el código (`internet-cafe`) |
|---|---|---|---|
| **V4.1.1 / V4.1.3** | Aplicación del principio de mínimo privilegio y control de acceso en el lado del servidor. | **Cumple** | Un rol de PostgreSQL por actor (`svc_web`, `svc_machine`, `svc_admin`, `svc_jobs`, ST-SEC-03) sin DDL, más `svc_migrator` solo para migraciones; **RLS** en `access_sessions`, `login_challenges`, `refresh_tokens` y `machines` (ST-SEC-05, #344). Autorización por rol en el servidor con `require_user` / `require_admin` (`Backend/app/security/dependencies.py`), que leen estado y rol de la base en cada petición. Pendiente en prod: configurar las `DATABASE_URL_*` por actor. |
| **V13.1.1 / V13.2** | Autenticación e integridad en las comunicaciones máquina-a-máquina (cliente de escritorio). | **Cumple** | Autenticación mediante firmas HTTP asimétricas conforme a **RFC 9421** (única autenticación del equipo desde SEC-14, que eliminó la credencial provisional y la variable `MACHINE_AUTH_MODE`) con verificación de marca de tiempo, nonce y cuerpo de petición. |

### 3.4 Capítulo V6 y V8: Criptografía almacenada y protección de datos

| ID ASVS | Requisito | Estado | Evidencia en el código (`internet-cafe`) |
|---|---|---|---|
| **V6.2.1 / V6.2.2** | Cifrado de datos personales sensibles en reposo mediante algoritmos autenticados modernos. | **Cumple** | Cifrado autenticado **AES-256-GCM** (`email_ct`, `full_name_ct`, `student_code_ct`) vinculado al contexto de columna mediante AAD `tabla.columna.id` (por ejemplo `users.email_ct.<uuid>`), junto con índices ciegos **HMAC-SHA256** para búsquedas sin descifrado. |
| **V8.3.4** | Los registros de auditoría no almacenan credenciales, tokens ni datos personales en claro. | **Cumple** | Bitácora `audit_log` sanitizada: registra eventos, identificadores internos y metadatos operativos sin almacenar contraseñas, tokens de sesión ni PII en texto claro. |

### 3.5 Capítulo V14: Configuración y gestión de secretos

| ID ASVS | Requisito | Estado | Evidencia en el código (`internet-cafe`) |
|---|---|---|---|
| **V14.2.1** | Los componentes de terceros se verifican contra vulnerabilidades conocidas. | **Cumple** | Verificado mediante `pip-audit` y `npm audit` (Sección 2). |
| **V14.3.3** | Las credenciales y llaves criptográficas no están codificadas en el repositorio. | **Cumple** | Secretos gestionados en *GitHub Environments* (`dev` / `prod`) y validados automáticamente por `gitleaks` en CI. |

---

## 4. Análisis dinámico con OWASP ZAP Baseline (`dev`)

* **Entorno objetivo:** Entorno `dev` del proyecto (`DEV_API_URL` en Render y `DEV_WEB_URL` en Vercel, referenciados en `docs/ops/despliegue-dev.md`).
* **URLs:** API `https://internet-cafe-tq03.onrender.com` y web `https://internet-cafe-dev.vercel.app` (públicas, ya publicadas en `docs/ops/despliegue-dev.md` y en el README de Backend; no hace falta acceso a los environments del repo).
* **Autorización:** Backend, responsable del entorno dev, autorizó el **baseline pasivo** contra esas dos URL el 04/12/2026 (revisión del PR #365).
* **Estado:** **Pendiente de ejecutar.** Antes de correrlo, despertar la API con `/healthz` (el plan free tarda ~50 s). Al terminar, agregar aquí el resumen: alertas por nivel y cuáles se aceptan o se corrigen.
* **Comando listo para ejecución inmediata tras habilitar URL y autorización:**
  ```bash
  docker run --rm -t ghcr.io/zaproxy/zaproxy:stable zap-baseline.py -t https://internet-cafe-tq03.onrender.com -J zap-api.json
  docker run --rm -t ghcr.io/zaproxy/zaproxy:stable zap-baseline.py -t https://internet-cafe-dev.vercel.app -J zap-web.json
  ```

---

## 5. Conclusiones y recomendaciones

1. **Controles de código y dependencias:** El proyecto cumple satisfactoriamente los controles críticos de OWASP ASVS (Argon2id, cookies `HttpOnly`/`Secure`/`SameSite=Strict`, cifrado AES-256-GCM y firmas RFC 9421) y presenta **0 vulnerabilidades** en `pip-audit` y `npm audit --omit=dev`.
2. **Acciones pendientes recomendadas:**
   * Habilitar **GitHub CodeQL** (*Settings → Code security → Code scanning → Default setup*). Solo lo puede hacer el administrador del repositorio; hasta entonces el análisis estático de SEC-12 queda **aplazado**, no cumplido.
   * Ejecutar `zap-baseline.py` contra dev (ya autorizado, sección 4) antes del paso a producción.
   * Corregir el límite por IP del login (defecto de SEC-11) antes del paso a producción.