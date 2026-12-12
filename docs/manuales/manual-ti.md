# Manual de TI

## Sistema de Registro de Acceso a Equipos por QR

| Campo | Valor |
|---|---|
| Documento | Manual de TI (instalación, enrolamiento, arranque y modos de la aplicación de escritorio) |
| Versión | 1.1 (ajustada en SM-02 con el funcionamiento verificado de web, escritorio y Backend) |
| Fecha | 11 de diciembre de 2026 |
| Sistema | Registro de acceso a equipos por QR, versión `v1.0.0` |
| Referencia | SRS-IC-001 v1.0 · historia HU-40 |
| Audiencia | Personal de TI que instala y da de alta los computadores de las salas |

**Contenido**

1. [Visión general](#1-visión-general)
2. [Requisitos](#2-requisitos)
3. [Descargar y verificar el instalador](#3-descargar-y-verificar-el-instalador)
4. [Instalar](#4-instalar)
5. [Enrolar el equipo](#5-enrolar-el-equipo)
6. [Arranque automático al iniciar sesión](#6-arranque-automático-al-iniciar-sesión)
7. [Modos de funcionamiento](#7-modos-de-funcionamiento)
8. [Modo kiosco: fail-open y limitaciones](#8-modo-kiosco-fail-open-y-limitaciones)
9. [Operación diaria: lo que muestra el equipo](#9-operación-diaria-lo-que-muestra-el-equipo)
10. [Mantenimiento: actualizar, reenrolar y retirar](#10-mantenimiento-actualizar-reenrolar-y-retirar)
11. [Solución de problemas](#11-solución-de-problemas)
12. [Lista de verificación por equipo](#12-lista-de-verificación-por-equipo)
13. [Seguridad del equipo](#13-seguridad-del-equipo)

> **Cómo leer este manual.** Los textos entre «» son los que muestra la aplicación, tal cual. Los
> textos entre comillas normales ("...") son de Windows u otros programas. Los comandos son de
> PowerShell.

---

## 1. Visión general

Cada computador de las salas ejecuta la aplicación de escritorio **Internet Cafe Desktop** (Java 21 y
JavaFX; el runtime va incluido en el instalador). La aplicación:

- muestra un **QR** que se renueva solo y que el estudiante escanea con su celular;
- cuando el estudiante confirma, muestra el **tablero de sesión** con su nombre y un cronómetro;
- envía un **latido** al servidor cada 60 segundos, por el que recibe cierres remotos y cambios de
  modo;
- se identifica ante el servidor con una **clave criptográfica propia** (ECDSA P-256), creada en el
  enrolamiento, con la que firma cada petición.

```mermaid
flowchart LR
    A[Descargar .msi y .sha256] --> B[Verificar SHA-256]
    B --> C[Instalar]
    C --> D[Enrolar con el código del administrador]
    D --> E[Registrar el arranque automático]
    E --> F[Verificar QR y modo]
```

**Roles.** El **administrador** crea la sala, asigna el modo y genera el código de enrolamiento en el
panel web. **TI** instala la aplicación, enrola el equipo con ese código y deja el arranque
configurado. Ver el [manual del administrador](manual-administrador.md#52-generar-el-código-de-enrolamiento).

## 2. Requisitos

| Requisito | Detalle |
|---|---|
| Sistema operativo | Windows 10 (22H2) o Windows 11, 64 bits. Funciona con Windows en español (los grupos se resuelven por SID). |
| Java | No hace falta instalarlo: va incluido en el `.msi`. |
| Red | Salida HTTPS (puerto 443) hacia la API. La aplicación usa **TLS 1.3** y conexión **directa**: no usa el proxy del sistema. |
| Hora de Windows | Sincronizada. La aplicación corrige desfases pequeños; la tolerancia de las firmas es de ±30 s. |
| Permisos | Una cuenta de **administrador de Windows** para instalar, enrolar y registrar el arranque. |
| Cuenta de uso | La cuenta de Windows con la que se usará el equipo a diario. Debe ser **la misma** con la que se enrola (sección 5). |
| Código de enrolamiento | Uno por equipo, generado por el administrador. Un solo uso, vence en 24 h. |
| TPM 2.0 | No se usa en esta versión. La clave del equipo se guarda en un archivo PKCS#12 protegido con DPAPI y permisos NTFS (sección 13). Existe un prototipo con TPM, fuera del alcance de `v1.0.0`. |

**Entorno verificado.** El flujo completo se probó en Windows 11 en español (build 10.0.26300) contra el
entorno dev: instalación, enrolamiento elevado, QR en modo pasivo, tarjeta flotante y bandeja, tablero
en pasivo y kiosco, reconexión, fallo prolongado y fail-open a los 3 minutos. Las evidencias están en
el issue #118 del repositorio.

## 3. Descargar y verificar el instalador

1. Descarga del **release oficial** del repositorio, en GitHub Releases, dos archivos de la misma
   versión: el instalador `.msi` y su `.sha256`. No uses instaladores de otro origen.
2. En PowerShell, en la carpeta de descarga, calcula el hash (cambia el nombre por el del archivo
   descargado):

   ```powershell
   Get-FileHash .\internet-cafe-desktop-v1.0.0.msi -Algorithm SHA256
   ```

3. Compara el valor `Hash` con el contenido del `.sha256`. **Si no coincide, no instales**: borra el
   archivo y vuelve a descargarlo.

**Opcional: comprobar a qué API apunta.** El `.msi` lleva fija la URL de la API del entorno para el
que se construyó. Para verla sin instalar:

```powershell
msiexec /a .\internet-cafe-desktop-v1.0.0.msi /qn TARGETDIR="$env:TEMP\msi-revision"
Get-ChildItem "$env:TEMP\msi-revision" -Recurse -Filter *.cfg | Get-Content
```

Debe aparecer una línea `java-options=-Dapi.base.url=<URL de producción>`.

## 4. Instalar

1. Abre el `.msi` ya verificado y sigue el asistente de Windows.
2. **Conserva la carpeta de instalación predeterminada**:
   `%ProgramFiles%\Internet Cafe Desktop\`. El script de arranque busca ahí el ejecutable; si cambias
   la carpeta, no lo encontrará.
3. El instalador crea el acceso en el menú Inicio y un acceso directo.

**Advertencia de SmartScreen.** El `.msi` todavía no tiene firma Authenticode (pendiente PEND-08), así
que Windows SmartScreen puede advertir que la aplicación no es reconocida. Solo si el instalador viene
del release oficial y su SHA-256 coincide, elige "Más información" y luego "Ejecutar de todas formas".

**Actualizaciones.** Una versión nueva se instala encima de la anterior, sin desinstalar: el
instalador la reemplaza y se conservan el enrolamiento y la configuración.

### 4.1 A qué API se conecta la aplicación

La aplicación toma la URL de la API de la primera de estas fuentes que tenga un valor:

| Orden | Fuente | Quién la define |
|---|---|---|
| 1 | El argumento `--api-base-url=<url>` al abrir la aplicación. | La tarea de arranque, si se registró con `-ApiBaseUrl` (sección 6). |
| 2 | La línea `-Dapi.base.url` del archivo `Internet Cafe Desktop.cfg`. | El `.msi`, que la trae fija para su entorno (sección 3). |
| 3 | La variable de entorno `API_BASE_URL`. | TI, solo para pruebas. |
| 4 | `http://localhost:8000`. | Valor de desarrollo; en una sala significa que falta configurar la URL. |

**La URL debe coincidir exactamente con la que espera el servidor.** Se escribe solo el origen (por
ejemplo, `https://api.ejemplo.invalid`), **sin `/api/v1` ni barra final**. Cada petición del equipo va
firmada e incluye la dirección a la que se envía: si difiere en un solo carácter de la URL pública
configurada en el servidor, la API rechaza la firma (error 401) aunque el equipo esté bien enrolado.

**Tema claro u oscuro.** La aplicación sigue el tema de Windows al abrirse ("Configuración" →
"Personalización" → "Colores"). No hay que configurarlo.

## 5. Enrolar el equipo

El enrolamiento da de alta el equipo ante el servidor. Se hace **una sola vez** por equipo, salvo que
se revoque su clave o se reinstale Windows.

**Antes de empezar:**

- el equipo debe tener conexión con la API;
- necesitas el **código de enrolamiento** de ese equipo, que te entrega el administrador;
- inicia sesión en Windows con **la cuenta que usará el equipo a diario**. La identidad y los datos
  del enrolamiento se protegen con DPAPI **para esa cuenta**: si enrolas con una cuenta y usas el
  equipo con otra, la aplicación no podrá leer su identidad.

**Pasos:**

1. Abre PowerShell y ejecuta la aplicación **elevada** con el argumento `--enroll`:

   ```powershell
   Start-Process -FilePath "$env:ProgramFiles\Internet Cafe Desktop\Internet Cafe Desktop.exe" -ArgumentList '--enroll' -Verb RunAs -Wait
   ```

2. Acepta el aviso de Control de cuentas de usuario (UAC). **Si UAC pide las credenciales de otra
   cuenta, cancela**: el enrolamiento quedaría protegido para esa otra cuenta y la cuenta de uso no
   podría leerlo. Si la cuenta de uso no es administradora, agrégala temporalmente al grupo de
   administradores, enrola y después quítale ese permiso: la aplicación sigue funcionando con una
   cuenta estándar.
3. En la ventana «Enrolar equipo», escribe el «Código de enrolamiento» («Ingresa el código de un solo
   uso entregado por TI.») y toca **«Enrolar»**. Verás «Enrolando equipo...».
4. Cuando aparezca «Equipo enrolado. La credencial se guardó de forma segura.», la ventana muestra el
   código del equipo, la sala y el modo. Compruébalos y cierra la ventana.
5. En el panel, el administrador verá el equipo como «Activo».

Si la aplicación no se abrió elevada, la ventana muestra el aviso de permisos y no deja enrolar:

![Enrolamiento sin permisos de administrador](insumos/capturas/desktop-enrolamiento-permisos.png)

**Cuidado con el código:** no lo reutilices, no lo pegues en chats ni lo incluyas en capturas. La
aplicación guarda la identidad del equipo de forma protegida y nunca la muestra ni la escribe en los
registros.

**Mensajes del enrolamiento:**

| Mensaje | Qué hacer |
|---|---|
| «Cierra la aplicación e iníciala con permisos de administrador para enrolar.» | Cierra y vuelve a abrirla con el comando del paso 1. |
| «El código debe tener entre 8 y 64 caracteres.» | Revisa que copiaste el código completo. |
| «El código no es válido, ya se usó o venció.» | Pide un código nuevo al administrador. Generar uno nuevo invalida el anterior. |
| «La clave de este equipo ya está registrada.» | No sigas reintentando. Pide al administrador que revise el equipo (puede estar enrolado con otro código) y, si corresponde, que revoque la clave y genere un código nuevo. |
| «Se alcanzó el límite de intentos. Espera antes de volver a intentarlo.» | Espera alrededor de un minuto. |
| «El servidor aceptó el equipo, pero no se pudo verificar o guardar el resultado. Contacta a TI antes de reintentar.» | No pidas otro código todavía. Revisa con el administrador si el equipo ya figura como enrolado y escala al equipo técnico. |
| «El enrolamiento se interrumpió. Vuelve a intentarlo.» | Revisa la red y repite el paso 3 con el mismo código, si no ha vencido. |

## 6. Arranque automático al iniciar sesión

El instalador **no** registra el inicio automático. Para que la aplicación se abra sola al iniciar
sesión en Windows, se usan dos scripts del repositorio, en la carpeta `desktop/packaging`:
`Register-Startup.ps1` y `Remove-Startup.ps1`.

1. Copia los dos scripts al equipo.
2. Abre PowerShell **como administrador** en la carpeta donde están.
3. Registra el arranque:

   ```powershell
   .\Register-Startup.ps1
   ```

El script crea (o reemplaza) la tarea programada **Internet Cafe Desktop**, que abre la aplicación
cuando inicia sesión la cuenta indicada. Por defecto usa la cuenta actual y la URL de API que trae el
`.msi`. La tarea usa la sesión interactiva de esa cuenta y **no guarda su contraseña**.

Para indicar otra cuenta o cambiar la URL de la API:

```powershell
.\Register-Startup.ps1 -UserAccount ".\cuenta-de-equipo" -ApiBaseUrl "https://api.ejemplo.invalid"
```

Reemplaza los valores de ejemplo por los aprobados para el entorno. La URL es el origen de la API,
**sin barra final** ni `/api/v1`. La cuenta indicada debe ser la misma con la que se enroló el equipo.

Para quitar el arranque automático:

```powershell
.\Remove-Startup.ps1
```

**Tenga en cuenta:**

- La tarea abre la aplicación **al iniciar sesión**. No es un servicio: si alguien cierra la
  aplicación, no se vuelve a abrir sola hasta el próximo inicio de sesión.
- La tarea se dispara al **iniciar sesión** y no al encender el equipo a propósito: la aplicación
  necesita el escritorio de la cuenta y su DPAPI para leer la identidad del equipo, y ninguno de los
  dos existe antes de que alguien inicie sesión.
- Si el script indica que no encontró el ejecutable, instala primero el `.msi` en la carpeta
  predeterminada.
- Solo puede haber una instancia de la aplicación por cuenta de Windows; si se abre otra, se cierra
  sola.

## 7. Modos de funcionamiento

El modo lo asigna el **administrador desde el panel**; no se configura en el equipo ni requiere
reinstalar. El equipo lo aplica en su próximo latido, **en hasta 65 segundos**.

| Modo | Comportamiento | Uso recomendado |
|---|---|---|
| **Kiosco** | Pantalla completa, encima de las demás ventanas, sin cerrar ni minimizar (si algo la minimiza, se restaura sola), hasta que un estudiante confirma su acceso. Muestra «MODO KIOSCO · ACCESO PRINCIPAL», «Sin sesión activa» y el QR, sin botón «Omitir». Al cerrar la sesión vuelve a bloquearse. | Salas donde todo uso debe quedar registrado. |
| **Pasivo** | Muestra el QR en una ventana normal, «Control de acceso», con la marca «Listo para escanear» y el botón «Omitir →»: «Omitir minimiza a la bandeja y pausa la generación de QR.». | Salas de uso libre. |

**El modo pasivo minimizado.** Al tocar «Omitir», el equipo deja de pedir QR al servidor y muestra:

- una **tarjeta flotante** en la esquina inferior derecha con el código y la sala, «Equipo en modo
  pasivo», «QR detenido (omitido)» y el botón **«Registrar acceso»**;
- un **icono azul en la bandeja del sistema**; con clic derecho, la opción «Registrar acceso».

Cualquiera de los dos «Registrar acceso» vuelve a mostrar el QR.

## 8. Modo kiosco: fail-open y limitaciones

### 8.1 Fail-open

Si el servidor deja de responder **3 minutos seguidos**, el kiosco **libera el equipo** para no dejar
la sala inutilizable. La pantalla muestra «Modo fail-open activo»: «La API no ha respondido durante 3
minutos. Se ha liberado el equipo según la configuración.».

- Mientras tanto, los usos **no quedan registrados**.
- Cuando el servidor vuelve a responder y no hay una sesión activa, el equipo vuelve al QR y se
  **bloquea de nuevo** sin intervención.

### 8.2 El kiosco no es un bloqueo de Windows

La aplicación no intercepta atajos del sistema operativo. En modo kiosco **siguen funcionando**:

- `Alt+Tab` (cambiar de ventana);
- la tecla Windows;
- `Ctrl+Alt+Supr`.

La aplicación sí bloquea `Alt+F4`, cerrar y minimizar mientras el equipo está bloqueado. Es una
limitación aceptada del MVP (SRS §3.4: el bloqueo a nivel de sistema operativo está fuera de alcance).
El control de las salas lo mantiene el **personal**. Recomendaciones:

- usar cuentas de Windows **sin privilegios de administrador** para los estudiantes (supuesto S-04
  del SRS);
- supervisión del personal en las salas en modo kiosco.

## 9. Operación diaria: lo que muestra el equipo

| Pantalla | Qué se ve |
|---|---|
| QR | «Escanea este código QR», el código del equipo, la sala, el QR y «Se renueva en» con una cuenta regresiva. El QR cambia cada 45 s (pide el siguiente 5 s antes) y cada uno dura 60 s. Mientras tanto, el equipo deja abierta una consulta de espera con el servidor (25 s), así que se entera de la confirmación al instante. |
| Tablero de sesión | Aparece en menos de 1 s tras la confirmación: «Sesión activa», nombre del estudiante, código enmascarado (solo los últimos dígitos), hora de inicio, cronómetro, «Últimos accesos» (5) y **«Cerrar sesión»**. Nunca muestra el correo. |
| Sin conexión | «QR no disponible» · «Se mostrará de nuevo cuando vuelva el servicio.», y el estado de reconexión: «Conectando…», «Reintentando conexión…» (reintentos cada 2, 4, 8… hasta 30 s) o «Fallo prolongado». En fallo prolongado aparecen el aviso «Contacta al soporte técnico», el botón **«Reintentar conexión»** (reintenta ya, sin esperar) y el enlace «Volver al inicio». La aplicación no se congela. |
| Conexión recuperada | «Conexión restablecida» · «Comunicación con el servidor recuperada». |
| Fail-open (kiosco) | «Modo fail-open activo», la marca «Equipo liberado», «QR no disponible» a la izquierda y «Equipo liberado: puedes utilizarlo» a la derecha con el aviso «Credenciales sin verificar». Abajo, **«Contactar soporte»** y **«Reintentar ahora»**. |

**Cierres automáticos de la sesión:**

| Evento | Qué pasa |
|---|---|
| El estudiante toca «Cerrar sesión» | Se cierra y vuelve el QR. |
| El estudiante cierra desde la web, o un administrador fuerza el cierre | El equipo lo detecta en su próximo latido (hasta 60 s) y vuelve al QR. |
| Se apaga Windows con la sesión abierta | La aplicación intenta cerrar la sesión al apagarse (espera hasta 3 s; queda como «Apagado del equipo»). |
| El equipo pierde la red o se apaga de golpe | El servidor cierra la sesión tras 3 min sin latido. |

## 10. Mantenimiento: actualizar, reenrolar y retirar

| Tarea | Pasos |
|---|---|
| **Actualizar** a una versión nueva | Descarga y verifica el nuevo `.msi` (sección 3) e instálalo encima. No hace falta reenrolar ni volver a registrar el arranque, salvo que cambie la URL de la API. |
| **Reenrolar** (clave revocada, Windows reinstalado o cambio de la cuenta de uso) | Pide al administrador que **revoque la clave** (si no lo hizo) y genere un **código nuevo**. Luego repite la sección 5 con la cuenta de uso. |
| **Cambiar de sala o de modo** | Lo hace el administrador desde el panel. No requiere tocar el equipo. |
| **Retirar** un equipo | Pide al administrador que lo **deshabilite** y **revoque su clave**. En el equipo, ejecuta `.\Remove-Startup.ps1` y desinstala la aplicación desde "Configuración" → "Aplicaciones". |

## 11. Solución de problemas

| Síntoma o mensaje | Causa probable | Qué hacer |
|---|---|---|
| SmartScreen advierte al instalar | El `.msi` no tiene firma Authenticode (PEND-08). | Verifica el SHA-256 y que venga del release oficial; luego "Más información" → "Ejecutar de todas formas". |
| «Equipo no disponible» · «No se enviará peticiones del equipo. Verifica el enrolamiento o contacta a TI.» al abrir | La aplicación no encuentra o no puede leer la identidad del equipo: no se enroló, o se enroló con otra cuenta de Windows. | Comprueba que la cuenta actual sea la misma del enrolamiento. Si no, reenrola (sección 10). |
| «QR no disponible» y «Fallo prolongado» | Sin conexión con la API. | Revisa la red y que la salida HTTPS (443) esté permitida sin proxy obligatorio. La aplicación reintenta sola (2, 4, 8 hasta 30 s). |
| El equipo está enrolado, hay red, pero todas sus peticiones dan error 401 | La URL de la API del equipo no coincide exactamente con la del servidor (por ejemplo, termina en `/` o incluye `/api/v1`). | Revisa la URL según la sección 4.1 y, si la fija la tarea de arranque, vuelve a registrarla con el origen correcto. |
| La aplicación se abre y se cierra sola enseguida | Ya hay otra instancia abierta en la misma cuenta de Windows (puede estar minimizada en la bandeja). | Busca el icono en la bandeja. Si no aparece, cierra el proceso desde el Administrador de tareas y ábrela de nuevo. |
| La aplicación intenta conectarse a `localhost` | Ninguna fuente define la URL de la API (sección 4.1). | Reinstala el `.msi` del entorno correcto o registra el arranque con `-ApiBaseUrl`. |
| El QR aparece pero los estudiantes no pueden confirmar | Equipo deshabilitado o clave revocada en el panel. | Revisa el estado del equipo con el administrador. Si la clave se revocó, reenrola. |
| El reloj de Windows está desfasado | Hora no sincronizada. | La aplicación corrige sola desfases pequeños. Si persiste, sincroniza la hora de Windows (tolerancia de ±30 s). |
| «Modo fail-open activo» | La API no respondió 3 minutos. | Revisa la red. El bloqueo vuelve solo al recuperar la conexión. |
| El cambio de modo no se aplica | El equipo lo recibe en el próximo latido. | Espera hasta 65 s. No reinstales. |
| La aplicación no abre al iniciar sesión | La tarea programada no existe o es de otra cuenta. | Ejecuta de nuevo `.\Register-Startup.ps1` como administrador con la cuenta correcta. |
| El script de arranque no encuentra la aplicación | El `.msi` no está instalado en la carpeta predeterminada. | Comprueba que exista `%ProgramFiles%\Internet Cafe Desktop\Internet Cafe Desktop.exe`. |
| `schtasks` devuelve un error al registrar o quitar la tarea | PowerShell no está elevado o la cuenta no existe. | Ejecuta PowerShell como administrador y revisa que la cuenta exista y pueda iniciar sesión. |
| El primer acceso del día tarda | La API del plan gratuito se suspende tras 15 min sin tráfico. | Esperar; en horario de salas un servicio externo la mantiene despierta. |

Si el problema persiste, escala al equipo técnico con: código del equipo, hora aproximada, mensaje en
pantalla y versión de la aplicación (se ve en el detalle del equipo del panel). **No envíes** códigos
de enrolamiento, capturas del QR ni datos de estudiantes.

## 12. Lista de verificación por equipo

Marca cada punto al dar de alta un equipo:

- [ ] El administrador creó la sala, asignó el modo y generó el código del equipo.
- [ ] El `.msi` viene del release oficial y su SHA-256 coincide.
- [ ] La aplicación está instalada en la carpeta predeterminada.
- [ ] El enrolamiento terminó con «Equipo enrolado. La credencial se guardó de forma segura.», con la
      cuenta de uso.
- [ ] La tarea **Internet Cafe Desktop** quedó registrada para la cuenta de uso.
- [ ] Al cerrar e iniciar sesión en Windows, la aplicación abre sola y muestra el QR.
- [ ] El panel muestra el equipo «Activo» y «En línea».
- [ ] Un registro de prueba (escanear, confirmar y cerrar sesión) funciona.
- [ ] En kiosco: la ventana ocupa la pantalla y no se deja cerrar ni minimizar.

## 13. Seguridad del equipo

- La identidad del equipo es una **clave privada** ECDSA P-256 creada en el propio equipo durante el
  enrolamiento. No la copies ni la muevas a otro equipo: cada equipo se enrola con su propia clave.

- Archivos que crea la aplicación:

  | Archivo | Contenido | Protección |
  |---|---|---|
  | `%ProgramData%\InternetCafe\machine-identity.p12` | La clave privada y su certificado. | Contraseña cifrada con DPAPI de la cuenta de uso. Permisos NTFS: control total para el propietario, SYSTEM y Administradores; solo lectura para Usuarios. |
  | `%LOCALAPPDATA%\InternetCafe\enrollment.bin` | Los datos que devolvió el servidor al enrolar (código del equipo, sala y modo). | Cifrado con DPAPI de la cuenta de uso. |
  | `%APPDATA%\InternetCafe\internet-cafe-desktop.lock` | El bloqueo que impide abrir dos instancias en la misma cuenta. | No contiene datos. |

  Los permisos se asignan por SID (S-1-5-18, S-1-5-32-544 y S-1-5-32-545), no por el nombre del grupo,
  y por eso funcionan igual en Windows en español o en inglés.

- Cada petición del equipo va **firmada** (RFC 9421) con un valor único por intento y, si lleva datos,
  con su resumen. Una petición alterada o repetida se rechaza. El equipo no usa contraseñas ni tokens
  provisionales.

- La aplicación solo usa **TLS 1.3**, se conecta **directo** (ignora el proxy del sistema) y solo confía
  en las autoridades de certificados que trae empaquetadas (ISRG Root X1 y X2, GTS Root R1 a R4). Un
  certificado instalado en Windows por un tercero, incluido un proxy de inspección, no la engaña: la
  conexión falla.

- Los registros técnicos (logs) no guardan códigos de enrolamiento, enlaces del QR, credenciales ni
  datos personales.

- Si un equipo se pierde, se reemplaza o puede estar comprometido, pide al administrador que **revoque
  su clave**.
