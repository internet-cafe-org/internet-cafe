# Internet Café — Escritorio

Aplicación de escritorio en **Java 21 + JavaFX 21** para los equipos del laboratorio. Gestiona la identidad criptográfica del equipo, el enrolamiento único, la pantalla de código QR dinámico, la espera del escaneo, el tablero de sesión activa, los modos kiosco/pasivo, el latido periódico y la tolerancia ante cortes de conexión.

---

## Requisitos

| Requisito | Uso |
|---|---|
| **JDK 21** completo (incluye `jlink` y `jpackage`) | Compilación, pruebas, imagen modular e instalador |
| **Gradle Wrapper** incluido (`gradlew.bat` / `./gradlew`, Gradle 8.10.2) | No requiere instalación global de Gradle |
| **Windows 10 / 11** | DPAPI, ACLs NTFS, tema del sistema, modo kiosco, scripts de arranque e instalador `.msi` |
| **[WiX Toolset 3.14](https://github.com/wixtoolset/wix3/releases/tag/wix3141rtm)** en el `PATH` | Solo para generar el instalador `.msi` (`jpackageMsi`) |

> En Linux o macOS se pueden compilar las clases y ejecutar las pruebas unitarias (`./gradlew test`), pero las funciones dependientes de Windows (DPAPI, registro, ACLs y `jpackageMsi`) quedan omitidas o inactivas.

---

## Estructura del módulo

```text
desktop/
├── build.gradle                     # Configuración Gradle, JavaFX 21.0.3, Spotless, Checkstyle, jlink y jpackageMsi
├── config/checkstyle/checkstyle.xml # Reglas de estilo Checkstyle
├── packaging/                       # Recursos del .msi (license.rtf) y scripts de inicio en Windows
│   ├── README.md
│   ├── Register-Startup.ps1
│   └── Remove-Startup.ps1
└── src/
    ├── main/
    │   ├── java/
    │   │   ├── module-info.java
    │   │   └── org/internetcafe/desktop/
    │   │       ├── AppConfig, AppLock, Main, WindowsDarkMode, WindowsElevation
    │   │       ├── AppModeManager, KioskController, PassiveModeController, TrayManager, SessionShutdownHook
    │   │       ├── contract/  # DTOs de comunicación con la API
    │   │       ├── identity/  # Clave ECDSA P-256, ACLs por SID, DPAPI, EnrollmentStore y TpmKeyPrototype
    │   │       ├── qr/        # Generación/rotación de QR, long-poll, monitor de red y HeartbeatService
    │   │       ├── screens/   # Pantallas JavaFX (Enroll, QR, Board, Offline, PassiveCard)
    │   │       ├── services/  # SecureHttpClient (TLS 1.3), ApiClient, EnrollmentService y ClockSkewAdjuster
    │   │       └── signing/   # Firmador RFC 9421 (RequestSigner)
    │   └── resources/
    │       ├── *.css          # Hojas de estilo claro/oscuro (styles, offline, passive)
    │       └── truststore/    # Raíces públicas PEM (ISRG Root X1/X2 y GTS Root R1-R4)
    └── test/
        └── java/org/internetcafe/desktop/
            ├── mock/          # MockApiServer y pruebas del simulador
            └── ...            # Pruebas JUnit 5 por módulo
```

---

## Comandos principales

Ejecuta desde `desktop/` (en PowerShell usa `.\gradlew.bat`; en Bash usa `./gradlew`). Desde la raíz del repositorio agrega `-p desktop` antes de la tarea (por ejemplo, `.\desktop\gradlew.bat -p desktop test`).

| Comando | Qué hace |
|---|---|
| `.\gradlew.bat test` | Ejecuta las pruebas unitarias JUnit 5 |
| `.\gradlew.bat check` | Ejecuta `test`, `spotlessCheck` y `checkstyleMain` / `checkstyleTest` |
| `.\gradlew.bat spotlessApply` | Formatea el código Java con Google Java Format |
| `.\gradlew.bat mockApi` | Levanta la API simulada local en `http://127.0.0.1:8000` |
| `.\gradlew.bat run -Pdev` | Arranca en perfil de desarrollo en **modo pasivo** (salta enrolamiento; apunta a `http://localhost:8000`) |
| `.\gradlew.bat run -Pdev -Pkiosk` | Arranca en perfil de desarrollo en **modo kiosco** |
| `.\gradlew.bat run --args=--enroll` | Abre la pantalla de enrolamiento (requiere terminal elevada en Windows) |
| `.\gradlew.bat jlink` | Construye la imagen runtime modular en `build/internet-cafe-desktop/` |
| `.\gradlew.bat jpackageMsi` | Genera el instalador `.msi` en `build/installer/` |

> **Nota sobre el perfil `-Pdev`:** usa datos de prueba (`AC-024`, `Laboratorio 1`) y crea `ApiClient` sin firmador de peticiones (`RequestSigner`), por lo que está pensado para probar interfaz y flujo local contra `mockApi`, no contra el backend real firmado.

---

## Configuración de la URL de la API

`AppConfig.getApiBaseUrl()` resuelve el origen de la API siguiendo este orden de prioridad:

1. **Argumento CLI** `--api-base-url=<url>` (procesado en `Main.applyApiBaseUrlArg` antes de iniciar JavaFX; permite que el script de arranque sobreescriba la URL del `.msi`).
2. **Propiedad JVM** `-Dapi.base.url=<url>` (valor fijado en el lanzador del `.msi` mediante `-PapiBaseUrl=...` al compilar).
3. **Variable de entorno** `API_BASE_URL`.
4. **Valor por defecto:** `http://localhost:8000`.

Reglas importantes:
- Debe ser una URL `http` o `https` válida sin credenciales, parámetros de consulta (`query`) ni fragmento (`#`).
- **Sin `/api/v1` al final:** el cliente normaliza la barra final, agrega `/api/v1` en las rutas del contrato y consulta `/healthz` en raíz.
- Con firma RFC 9421 activa, la URL configurada debe coincidir exactamente con `PUBLIC_API_BASE_URL` del backend; de lo contrario, `@target-uri` no coincide y la API responde `401`.

---

## API simulada local (`DSK-07`)

Permite probar la interfaz de escritorio sin levantar el backend real:

```powershell
.\gradlew.bat mockApi
```

Variables de entorno opcionales:
- `MOCK_API_PORT`: puerto de escucha (por defecto `8000`).
- `MOCK_LONG_POLL_DELAY_MS`: demora en milisegundos para `/api/v1/long-poll` y `/api/v1/machine/challenges/wait` (en `challenges/wait`, si vale `0`, espera `25000` ms simulando el timeout real del servidor y responde `waiting`).

| Endpoint simulado | Respuesta |
|---|---|
| `GET /healthz` | `200 {status, service}` |
| `POST /api/v1/registro` | `202 {estado, mensaje}` |
| `POST /api/v1/machine/enroll` | `201 {machine_id, code, lab, mode, keyid}` |
| `GET /api/v1/credencial-provisional` (`X-Device-ID`) | `200 {credencial_temporal, expiracion_segundos}` |
| `GET /api/v1/long-poll?ultimo_evento_id=...` | `200 {evento_id, tipo, datos}` |
| `POST /api/v1/machine/challenges` (`X-Machine-Code`) | `201 {challenge_id, qr_url, expires_at, rotate_after_s}` |
| `GET /api/v1/machine/challenges/wait` | `200 {status: "waiting", session: null, user: null}` |

Los códigos `404` (ruta desconocida), `405` (método no permitido) y `400` (cabecera requerida ausente) son convenciones del simulador. El servidor solo escucha en `127.0.0.1` y no escribe cuerpos, cabeceras ni query strings en el log. El código vive en `src/test/java/org/internetcafe/desktop/mock/`.

---

## Identidad, enrolamiento y seguridad

### Identidad del equipo (`DSK-03a`)
- Genera un par de claves **ECDSA P-256** y un certificado autofirmado guardados en `%ProgramData%\InternetCafe\machine-identity.p12`. Si ya existe una identidad válida, se reutiliza sin sobrescribirse.
- La contraseña aleatoria del almacén PKCS12 se protege con **Windows DPAPI** para la cuenta de Windows actual (`MachineIdentityPasswordStore`).
- Expone la clave pública como JWK EC P-256 (`kty`, `crv`, `x`, `y`) junto con su *thumbprint* SHA-256 según RFC 7638.
- En Windows aplica ACLs NTFS resolviendo los grupos por **SID** con JNA (`Advapi32Util.getAccountBySid`) para funcionar en cualquier idioma del sistema operativo:
  - Propietario, `S-1-5-18` (`SYSTEM`) y `S-1-5-32-544` (`Administrators`, si se resuelve): control total.
  - `S-1-5-32-545` (`Users`, con respaldo en `S-1-5-11` `Authenticated Users`): solo lectura para que la aplicación pueda operar bajo una cuenta estándar.

### Enrolamiento (`DSK-03b`)
- Se inicia pasando `--enroll` con privilegios de administrador en Windows y conexión a la API.
- El operador ingresa el código de un solo uso emitido por TI; el cliente firma sus bytes UTF-8 exactos con la clave privada P-256 local y envía el JWK público más la prueba `r||s` a `POST /api/v1/machine/enroll`.
- Si el servidor aprueba, la respuesta (`machine_id`, `code`, `lab`, `mode`, `keyid`) se guarda en `%LOCALAPPDATA%\InternetCafe\enrollment.bin` cifrada con DPAPI para la cuenta actual.
- Ejecuta el enrolamiento y el uso cotidiano de la app bajo la **misma cuenta de Windows** (sin ingresar credenciales de otra cuenta en el diálogo UAC).

### Firma de peticiones (`DSK-12b` / `SEC-14`) y TLS (`DSK-13`)
- **Firma RFC 9421:** todas las peticiones operativas de máquina (`/api/v1/machine/challenges`, `/api/v1/machine/challenges/wait`, `/api/v1/machine/heartbeat`, `/api/v1/machine/sessions/current` y `/api/v1/machine/sessions/current/end`) se firman con el perfil `ecdsa-p256-sha256` (etiqueta `sig1`), nonce nuevo por intento, `Content-Digest` en peticiones con cuerpo y compensación automática de desfase horario a partir de la cabecera `Date` (`ClockSkewAdjuster`). No se usan tokens provisionales; la firma es la única autenticación aceptada por el backend.
- **Conexión segura (`SecureHttpClient`):** negocia únicamente **TLS 1.3**, ignora el proxy del sistema (conexión directa) y confía exclusivamente en las raíces públicas empaquetadas en `src/main/resources/truststore/` (`ISRG Root X1/X2` de Let's Encrypt y `GTS Root R1–R4` de Google Trust Services).

---

## Flujo de pantallas y operación

- **Arranque y tema (`WindowsDarkMode`):** al iniciar, `AppLock` toma un bloqueo exclusivo en `%APPDATA%\InternetCafe\internet-cafe-desktop.lock` para garantizar una única instancia por usuario. La interfaz consulta `AppsUseLightTheme` en el registro de Windows y aplica automáticamente las hojas de estilo claras u oscuras (`styles.css` / `styles-dark.css`, `offline.css`, `passive.css` / `passive-dark.css`).
- **Pantalla QR (`DSK-05a`, `DSK-05b`):** `QrScreen` solicita un reto a `POST /api/v1/machine/challenges` y lo renueva con un margen de seguridad antes de `rotate_after_s` (5 s por defecto; hasta 3 reintentos ante errores del backend). En paralelo, `ChallengeWaitService` ejecuta long-poll (`GET /api/v1/machine/challenges/wait?timeout=25`) en hilo virtual con backoff de 1 s a 10 s ante fallos de red (`IDLE`, `WAITING`, `APPROVED`, `STOPPED`). Los enlaces y tokens de los retos no se escriben en los logs.
- **Tablero de sesión (`BoardScreen`, `ST-DSK-02`):** al aprobarse el acceso, detiene la rotación del QR y muestra el nombre del usuario, código enmascarado, hora de inicio, cronómetro, últimos 5 accesos cerrados (leídos de `recent_accesses` en `GET /api/v1/machine/sessions/current`) y el botón **Cerrar sesión** (`POST /api/v1/machine/sessions/current/end` con motivo `user_logout_pc`).
- **Modo kiosco y pasivo (`DSK-11`):**
  - En modo kiosco, la ventana ocupa pantalla completa, se mantiene encima (`alwaysOnTop`), ignora solicitudes de cierre y revierte intentos de minimizado mientras está bloqueada. Se libera cuando hay una sesión activa, cuando el equipo pasa a modo pasivo (bandeja del sistema + `PassiveCard`) o tras 3 minutos continuos sin respuesta de la API (**fail-open** en `OfflineScreen`); al recuperarse `/healthz` sin sesión activa, vuelve al QR y bloquea de nuevo.
  - **Limitación aceptada para el MVP:** JavaFX no bloquea atajos del sistema operativo como `Ctrl+Alt+Supr`, `Alt+Tab` o la tecla Windows; la aplicación no instala interceptores de teclado.
- **Latido y cierre al apagar (`DSK-08`, `HU-34`):** `HeartbeatService` envía `POST /api/v1/machine/heartbeat` cada 60 s (timeout 5 s), lo que permite detectar cierres remotos y cambios de modo en 65 s o menos. Al terminar la JVM con sesión activa, `SessionShutdownHook` intenta cerrarla con motivo `machine_shutdown` (timeout 3 s), registrando en el log únicamente la clase de excepción si falla.

---

## Instalador `.msi` y arranque automático (`DSK-14a`, `DSK-14b`)

### Generar el `.msi` localmente (en Windows con WiX 3.14)

```powershell
$env:JAVA_HOME = "C:\Program Files\Java\jdk-21"
.\gradlew.bat jpackageMsi -PapiBaseUrl=https://api.ejemplo.invalid -PappVersion=1.0.0
```

- El instalador queda en `desktop/build/installer/Internet Cafe Desktop-<version>.msi`.
- La imagen `jlink` incluye explícitamente el módulo `jdk.crypto.ec` (requerido para claves P-256 y TLS 1.3) y `jpackage` propaga `-Dapi.base.url=...` al lanzador mediante `--java-options`.
- El `--win-upgrade-uuid` está fijo en `7F3A1B2C-9D4E-5F60-A7B8-C9D0E1F2A3B4` para conservar `%ProgramData%\InternetCafe` al actualizar.

### Arranque al iniciar sesión

Los scripts PowerShell viven en `desktop/packaging/` y requieren ejecutarse como administrador después de instalar el `.msi` en la ruta predeterminada (`%ProgramFiles%\Internet Cafe Desktop\Internet Cafe Desktop.exe`):

```powershell
# Registrar arranque para el usuario actual (opcionalmente pasando otra cuenta o URL de API)
.\Register-Startup.ps1
.\Register-Startup.ps1 -UserAccount "EQUIPO\usuario" -ApiBaseUrl "https://api.ejemplo.invalid"

# Eliminar la tarea programada
.\Remove-Startup.ps1
```

---

## Prototipo de clave con TPM (`ST-DSK-01`)

`TpmKeyPrototype` (en el paquete `identity`) evalúa una clave EC P-256 no exportable respaldada por Windows mediante `SunMSCAPI`. Es un prototipo experimental documentado en [docs/desktop/ST-DSK-01-tpm-sunmscapi.md](../docs/desktop/ST-DSK-01-tpm-sunmscapi.md) y no reemplaza todavía a `MachineIdentityStore`.

---

## Documentación relacionada

- Guía de packaging e icono del `.msi`: [packaging/README.md](packaging/README.md)
- Flujo oficial de release y verificación del `.msi`: [docs/ops/release-msi.md](../docs/ops/release-msi.md)
- Insumos de Desktop para el manual de TI: [docs/manuales/insumos/desktop.md](../docs/manuales/insumos/desktop.md)
- Verificación de Windows y modo kiosco: [docs/ops/verificacion-windows-kiosco.md](../docs/ops/verificacion-windows-kiosco.md)
- Contrato de la API: [Backend/contrato.md](../Backend/contrato.md)
