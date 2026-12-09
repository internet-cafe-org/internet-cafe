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
4. **Análisis dinámico (OWASP ZAP Baseline):** Preparado y pendiente de autorización y acceso a la URL del entorno `dev`.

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
| **V2.2.1** | Controles anti-automatización y bloqueo contra ataques de fuerza bruta y relleno de credenciales. | **Cumple** | Bloqueo temporal de cuenta por 15 minutos tras 5 intentos fallidos (`AUTH_ACCOUNT_LOCKED`, HTTP `423`) y *rate limiting* de 10 req/min por cuenta/IP (`SEC-09`). |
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
| **V4.1.1 / V4.1.3** | Aplicación del principio de mínimo privilegio y control de acceso en el lado del servidor. | **Cumple** | Separación de roles en PostgreSQL (`svc_migrator` exclusivo para migraciones DDL y rol de aplicación con permisos DML mínimos) y validación de autorización por rol en el servidor (`require_admin` / usuario autenticado en `Backend/app/dependencies/`). |
| **V13.1.1 / V13.2** | Autenticación e integridad en las comunicaciones máquina-a-máquina (cliente de escritorio). | **Cumple** | Autenticación mediante firmas HTTP asimétricas conforme a **RFC 9421** (`MACHINE_AUTH_MODE=signature`, modo de transición `dual` retirado en `SEC-14`) con verificación de marca de tiempo, nonce y cuerpo de petición. |

### 3.4 Capítulo V6 y V8: Criptografía almacenada y protección de datos

| ID ASVS | Requisito | Estado | Evidencia en el código (`internet-cafe`) |
|---|---|---|---|
| **V6.2.1 / V6.2.2** | Cifrado de datos personales sensibles en reposo mediante algoritmos autenticados modernos. | **Cumple** | Cifrado autenticado **AES-256-GCM** (`email_ct`, `full_name_ct`, `student_code_ct`) vinculado al contexto de columna mediante AAD (`tabla.columna`), junto con índices ciegos **HMAC-SHA256** para búsquedas sin descifrado. |
| **V8.3.4** | Los registros de auditoría no almacenan credenciales, tokens ni datos personales en claro. | **Cumple** | Bitácora `audit_logs` sanitizada: registra eventos, identificadores internos y metadatos operativos sin almacenar contraseñas, tokens de sesión ni PII en texto claro. |

### 3.5 Capítulo V14: Configuración y gestión de secretos

| ID ASVS | Requisito | Estado | Evidencia en el código (`internet-cafe`) |
|---|---|---|---|
| **V14.2.1** | Los componentes de terceros se verifican contra vulnerabilidades conocidas. | **Cumple** | Verificado mediante `pip-audit` y `npm audit` (Sección 2). |
| **V14.3.3** | Las credenciales y llaves criptográficas no están codificadas en el repositorio. | **Cumple** | Secretos gestionados en *GitHub Environments* (`dev` / `prod`) y validados automáticamente por `gitleaks` en CI. |

---

## 4. Análisis dinámico con OWASP ZAP Baseline (`dev`)

* **Entorno objetivo:** Entorno `dev` del proyecto (`DEV_API_URL` en Render y `DEV_WEB_URL` en Vercel, referenciados en `docs/ops/despliegue-dev.md`).
* **Estado:** **Pendiente / Bloqueado por permisos de acceso al entorno y autorización.**
* **Detalle del bloqueo:** Las variables `DEV_API_URL` y `DEV_WEB_URL` residen en *Settings → Environments → dev* del repositorio, sección restringida a administradores (*"You don't have access to repository options"*). Asimismo, por política de seguridad del proyecto, todo escaneo dinámico contra infraestructura desplegada requiere autorización explícita del responsable del entorno `dev`.
* **Comando listo para ejecución inmediata tras habilitar URL y autorización:**
  ```bash
  docker run --rm -t ghcr.io/zaproxy/zaproxy:stable zap-baseline.py -t "\$DEV_API_URL" -J zap-report.json
  ```

---

## 5. Conclusiones y recomendaciones

1. **Controles de código y dependencias:** El proyecto cumple satisfactoriamente los controles críticos de OWASP ASVS (Argon2id, cookies `HttpOnly`/`Secure`/`SameSite=Strict`, cifrado AES-256-GCM y firmas RFC 9421) y presenta **0 vulnerabilidades** en `pip-audit` y `npm audit --omit=dev`.
2. **Acciones pendientes recomendadas:**
   * Habilitar **GitHub CodeQL** en *Security and quality → Code scanning* para cobertura continua de análisis estático.
   * Compartir las URLs de `dev` (`DEV_API_URL` / `DEV_WEB_URL`) y autorizar la ejecución de `zap-baseline.py` antes del paso a producción.