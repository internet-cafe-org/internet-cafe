# Documento de Seguridad del Sistema (SEC-13)

**Proyecto:** Registro de Acceso QR · MVP  
**Historia:** HU-40 (#54) · **Tarea:** SEC-13 (#75)  
**Estado:** Versión final de entrega (basada en SRS v1.0 y Sección 4 del Backlog aprobada por el PO)  
**Fecha:** 02/12/2026  

---

## 1. Propósito y alcance

Este documento consolida la arquitectura de seguridad implementada en el Producto Mínimo Viable (MVP) de **Registro de Acceso QR**, detallando los controles técnicos activos, las **desviaciones aprobadas** respecto al SRS v1.0, los **recortes funcionales con impacto en seguridad** y los **riesgos aceptados** formalmente en la Sección 4 de `docs/backlog/backlog-mvp.md`.

---

## 2. Arquitectura y controles de seguridad implementados

### 2.1 Autenticación de usuarios y gestión de sesiones (SRS §12.2)
* **Política de contraseñas (`RF-AUT-11`):** Longitud obligatoria entre **10 y 128 caracteres**, sin truncamiento ni exigencia artificial de símbolos especiales (se admiten frases largas).
* **Almacenamiento de credenciales:** Hash unidireccional **Argon2id** con los parámetros mínimos recomendados por OWASP (`memory_cost=19456` / 19 MiB, `time_cost=2`, `parallelism=1`). Nunca se almacenan contraseñas en texto plano.
* **Protección contra fuerza bruta (`SEC-09`):**
  * Bloqueo temporal de cuenta por **15 minutos** tras **5 intentos fallidos** de contraseña consecutivos (`AUTH_ACCOUNT_LOCKED`, HTTP `423`).
  * Límite de tasa (*rate limiting*) de **10 peticiones por minuto** por cuenta o IP en rutas sensibles de autenticación y escaneo QR (`429 Too Many Requests`).
* **Cookies y tokens de sesión:** Emisión de tokens JWT con *refresh token* transportado en cookie segura configurada con los atributos `HttpOnly=True`, `Secure` (en entornos HTTPS) y `SameSite=Strict` bajo el ámbito `Path=/api/v1/auth`, complementada con validación CSRF adicional.

### 2.2 Autenticación e integridad de los equipos de escritorio (RNF-SEG-02 · SRS §12.4)
* **Firma criptográfica por petición:** Cada solicitud desde la aplicación de escritorio hacia la API se firma utilizando criptografía asimétrica conforme a **RFC 9421**, garantizando integridad, autenticidad y protección contra repetición (*replay*).
* **Modo de autenticación:** El modo provisional (`MACHINE_AUTH_MODE=dual`) utilizado durante la integración inicial fue eliminado (`SEC-14`), operando exclusivamente bajo firma asimétrica (`signature`).

### 2.3 Protección de datos personales y privacidad (RNF-SEG-03 · RNF-PRI-01 · SRS §12.7)
* **Cifrado en reposo a nivel de aplicación:** Los datos personales identificables (correo institucional, nombre completo y código estudiantil) se cifran con **AES-256-GCM** (`email_ct`, `full_name_ct`, `student_code_ct`) utilizando llaves independientes de la base de datos.
* **Búsquedas sin descifrado masivo:** Las consultas administrativas por correo o código emplean índices ciegos (*blind index*) basados en **HMAC-SHA256**.
* **Cifrado en tránsito:** Comunicación cliente-servidor mediante **HTTPS (TLS 1.2+ y TLS 1.3 en escritorio)** y conexión obligatoria cifrada hacia PostgreSQL (`sslmode=require`).
* **Consentimiento y auditoría:** Registro obligatorio de marca de tiempo de consentimiento (`privacy_consent_at`) durante el alta (`W-02`) y bitácora de eventos de seguridad (`audit_logs`) libre de secretos, tokens o datos personales en texto plano.

### 2.4 Seguridad en el repositorio y ciclo de desarrollo (RNF-SEG-05)
* **Prevención de fuga de secretos:** Escaneo automatizado mediante `gitleaks` en el flujo de integración continua (`ci-ok`) y *secret scanning* con *push protection* activo en GitHub.
* **Gestión de secretos:** Las llaves criptográficas de desarrollo se generan localmente con `tools/keys` en rutas excluidas por `.gitignore`, mientras que las credenciales de `dev` y `prod` residen exclusivamente en los *GitHub Environments* correspondientes.

---

## 3. Desviaciones técnicas aprobadas respecto al SRS v1.0

De acuerdo con la Sección 4 de `docs/backlog/backlog-mvp.md`, las siguientes implementaciones difieren del diseño original del SRS v1.0 por razones técnicas o de alcance del MVP:

| Componente / Requisito | Especificación en SRS v1.0 | Implementación final en el MVP | Justificación técnica |
|---|---|---|---|
| **Registro de usuarios (Escenario E-01 / `RF-AUT-02`)** | Registro con verificación mediante código OTP de 6 dígitos enviado al correo. | Registro directo sin OTP (`REQUIRE_EMAIL_VERIFICATION=false`). La API responde `202` y la web inicia sesión automáticamente; si la cuenta ya existe, muestra un mensaje genérico (*"Si ya tienes cuenta, inicia sesión"*). | La entrega de correo depende de la configuración del dominio institucional (`PEND-02`). El flujo con OTP queda diferido a **HU-24** (*Debería*). |
| **Aislamiento de base de datos (`RNF-SEG-04` · §12.8)** | Cuatro roles de base de datos distintos por actor con políticas Row-Level Security (RLS). | Dos roles de servicio en PostgreSQL: rol **migrador** (`svc_migrator`, usado únicamente en workflows de migración Alembic) y rol **aplicación** (restringido a `SELECT`, `INSERT` y `UPDATE`, sin permisos DDL ni `DELETE` masivo). | Simplificación operativa para el MVP manteniendo el principio de mínimo privilegio entre ejecución y migración. Los roles granulares con RLS pasan a **HU-27** (*Podría*). |
| **Almacenamiento de clave del equipo (`PEND-04`)** | Clave privada del equipo no exportable protegida por hardware mediante TPM. | Keystore **PKCS#12** almacenado en `ProgramData` protegido mediante listas de control de acceso (ACL) del sistema operativo. | El soporte nativo para TPM en Windows vía `SunMSCAPI` se validó a nivel de prototipo (`ST-DSK-01` / **HU-28**), quedando su integración productiva como mejora futura (*Podría*). |
| **Bloqueo de modo kiosco (`RF-EQU-04`)** | Bloqueo total de teclas del sistema (`Alt+F4`, `Alt+Tab` y tecla `Windows`). | Bloqueo efectivo de cierre de ventana (`Alt+F4`) y minimización en JavaFX. Las combinaciones del sistema operativo (`Win`, `Alt+Tab`, `Ctrl+Alt+Supr`) no se interceptan desde la aplicación. | Limitación inherente al *sandbox* de JavaFX sin controladores a nivel de kernel o políticas GPO de Windows. |
| **Datos asociados de cifrado AAD (§12.7)** | AAD estructurado como `tabla.columna.id`. | AAD estructurado como `tabla.columna`. | El `TypeDecorator` de SQLAlchemy cifra el valor antes de conocer el `id` autogenerado de la fila en inserciones nuevas. |
| **Tiempos de detección en PC (`RF-EQU-05`, `RF-SES-06`, `RF-SES-09`)** | Detección e inactividad ≤ 60 segundos. | Ventana efectiva de **≤ 65 segundos** (latido cada 60 s más margen de latencia de red) y cierre por inactividad a los 3 minutos. | Evita falsos positivos por latencia de red entre el equipo y Render/Neon. |
| **Entornos y despliegue (§13.1)** | Entorno de *staging* y ramas efímeras de Neon por cada Pull Request. | Dos entornos aislados (**`dev`** y **`prod`**) con proyectos independientes en Neon y Render; pruebas de CI sobre contenedor PostgreSQL efímero. Producción despliega únicamente desde etiquetas firmadas/versionadas `v*`. | Optimización de recursos de infraestructura manteniendo aislamiento total entre datos de prueba y producción. |

---

## 4. Recortes funcionales con impacto en seguridad

Las siguientes funcionalidades contempladas en el SRS no forman parte del alcance obligatorio (*Debe*) del MVP y fueron reprogramadas o descartadas:

1. **Recuperación de contraseña y cambio de contraseña (`RF-AUT-03`, `RF-AUT-09`, `RF-AUT-10`):** No disponibles en la interfaz web del MVP al no contar con envío de correos activo (diferido a **HU-24** y **HU-25**).
2. **Gestión y bloqueo de usuarios desde panel web (`RF-ADM-08`):** El bloqueo de cuentas comprometidas o indebidas (`RN-12`) se ejecuta mediante comandos administrativos de consola (CLI) en el servidor (`create-admin` y `block-user`, implementados en **BE-20**) en lugar de interfaz gráfica (**HU-26**).
3. **Cierre de sesión por apagado del equipo (`RF-EQU-10`, motivo `machine_shutdown`):** No se captura el evento de apagado del sistema operativo; la sesión se libera automáticamente mediante el mecanismo de expiración por inactividad (3 minutos) hasta la implementación de **HU-34**.
4. **Reinicio automático (*watchdog*) de la aplicación de escritorio (`RF-EQU-02`):** No se incluye un proceso supervisor propio; la persistencia al arranque se delega a un script de inicio configurado por TI (`DSK-14b`).

---

## 5. Matriz de riesgos aceptados (Sección 4)

Los siguientes riesgos residuales fueron evaluados y aceptados formalmente por el Product Owner para la salida del MVP, junto con sus controles compensatorios:

| ID | Riesgo identificado | Causa / Origen | Controles de mitigación activos | Plan de cierre |
|---|---|---|---|---|
| **RSK-01** | **Suplantación de registro con correo de otro estudiante:** Al no existir verificación por código OTP al registrarse, un tercero podría crear una cuenta usando el correo institucional de otra persona. | Dependencia externa del dominio de correo institucional (`PEND-02`) y desactivación temporal de OTP (`REQUIRE_EMAIL_VERIFICATION=false`). | 1. Validación estricta de formato de dominio institucional (`PEND-06`).<br>2. Trazabilidad en `audit_logs` con IP y marca de tiempo.<br>3. Capacidad de suspensión inmediata de cuenta e invalidación de sesiones mediante CLI (`block-user`, `BE-20`). | Activación del flujo de verificación por correo en **HU-24**. |
| RSK-02 | Enumeración de cuentas registradas durante el alta: El inicio de sesión automático posterior al registro permite inferir si un correo ya estaba registrado cuando el auto-login falla. | Comportamiento derivado del registro sin paso intermedio de OTP (Escenario E-01). | 1. Respuesta uniforme (202) en el endpoint de registro y mensaje genérico en interfaz ("Si ya tienes cuenta, inicia sesión"), equivalente al login estándar.
2. Límite de peticiones por IP/cuenta (SEC-09) para frenar consultas automatizadas. | Se mitiga completamente al habilitar verificación por OTP en HU-24. |
| RSK-03 | Acceso local al almacén de claves del equipo (PKCS#12): Dado que la aplicación de escritorio se ejecuta bajo la sesión del estudiante en Windows, un usuario con conocimientos técnicos podría leer el archivo PKCS#12 en ProgramData y utilizar la clave privada desde ese mismo equipo. | Ausencia de integración productiva con chip TPM o servicio privilegiado de Windows en el MVP. | 1. Permisos restrictivos de archivo (ACL) en ProgramData.
2. Alcance criptográfico limitado exclusivamente a la identidad de ese equipo específico y su sesión activa (amenaza T-15 del SRS), sin comprometer otros equipos ni la base de datos. | Migración a clave no exportable respaldada por hardware TPM vía SunMSCAPI (evaluado en ST-DSK-01, historia HU-28). |
| RSK-04 | Evasión de la pantalla de kiosco en Windows: Un usuario puede salir de la vista de kiosco utilizando atajos propios del sistema operativo como la tecla Windows o Ctrl+Alt+Supr. | Limitación técnica de las aplicaciones de escritorio basadas en JavaFX sin bloqueo a nivel de sistema operativo. | 1. Bloqueo de cierre estándar (Alt+F4) y minimización en la interfaz.
2. Limitación documentada para el personal de TI de la universidad (DSK-15 y manual de despliegue), recomendando políticas de grupo (GPO) o modo kiosco nativo de Windows en los laboratorios. | Aplicación de políticas de estación de trabajo por parte de TI de la institución. |

6. Referencias

• docs/srs/SRS-registro-acceso-qr.md — Especificación de Requisitos de Software (Sección 6.3 RNF-SEG y Sección 12 Arquitectura de seguridad).
• docs/backlog/backlog-mvp.md — Sección 4 (Alcance del MVP: recortes, desviaciones y riesgos aceptados).
• docs/desktop/ST-DSK-01-tpm-sunmscapi.md — Prototipo técnico de claves no exportables con TPM (SunMSCAPI).
• docs/manuales/insumos/seguridad.md — Parámetros de seguridad y privacidad para manuales de usuario y administrador.
• docs/seguridad/asvs-sec12.md — Verificación OWASP ASVS, análisis de dependencias y escaneo dinámico ZAP (SEC-12).
