# Manual del administrador

## Sistema de Registro de Acceso a Equipos por QR

| Campo | Valor |
|---|---|
| Documento | Manual del administrador (panel web y CLI de administración) |
| Versión | 1.1 (ajustada en SM-02 con el funcionamiento verificado de web, escritorio y Backend) |
| Fecha | 11 de diciembre de 2026 |
| Sistema | Registro de acceso a equipos por QR, versión `v1.0.0` |
| Referencia | SRS-IC-001 v1.0 · historia HU-40 |
| Audiencia | Personal de la universidad que administra salas, equipos, accesos y usuarios |

**Contenido**

1. [Responsabilidades y alcance](#1-responsabilidades-y-alcance)
2. [Entrar al panel](#2-entrar-al-panel)
3. [Salas](#3-salas)
4. [Equipos](#4-equipos)
5. [Detalle de un equipo: modo, enrolamiento y estado](#5-detalle-de-un-equipo-modo-enrolamiento-y-estado)
6. [Accesos: consulta, exportación y cierre forzado](#6-accesos-consulta-exportación-y-cierre-forzado)
7. [Usuarios](#7-usuarios)
8. [CLI de administración](#8-cli-de-administración)
9. [Reglas del sistema que conviene conocer](#9-reglas-del-sistema-que-conviene-conocer)
10. [Atender a un estudiante: mensajes y qué hacer](#10-atender-a-un-estudiante-mensajes-y-qué-hacer)
11. [Limitaciones conocidas de esta versión](#11-limitaciones-conocidas-de-esta-versión)
12. [Buenas prácticas de seguridad](#12-buenas-prácticas-de-seguridad)
13. [Anexo: códigos de error de la API](#13-anexo-códigos-de-error-de-la-api)

> **Cómo leer este manual.** Los textos entre «» son los que aparecen en la pantalla, tal cual. Los
> nombres de los botones van en **negrita**. `<equipo>` o `<n>` marcan un dato que cambia en cada caso.
> Lo que usa el estudiante está en el [manual del estudiante](manual-estudiante.md) y la instalación
> de los equipos, en el [manual de TI](manual-ti.md).

---

## 1. Responsabilidades y alcance

El administrador:

- organiza las **salas** y asigna los **equipos** a cada una;
- genera los **códigos de enrolamiento** que TI usa para dar de alta un equipo;
- define el **modo** de cada equipo (pasivo o kiosco) y lo **habilita o deshabilita**;
- **consulta y exporta** los accesos y **fuerza el cierre** de una sesión cuando hace falta;
- **bloquea o desbloquea** cuentas, **activa** cuentas pendientes y **asigna el rol** de administrador.

Todas las acciones del panel y del CLI **quedan auditadas**: el sistema guarda quién hizo qué y
cuándo.

**Flujo de alta de un equipo nuevo** (escenario E-05 del SRS):

```mermaid
sequenceDiagram
    participant A as Administrador
    participant P as Panel web
    participant T as Personal de TI
    participant E as Equipo (Windows)
    A->>P: Asigna sala y modo al equipo
    A->>P: Genera el código de enrolamiento
    P-->>A: Código (se muestra una sola vez, vence en 24 h)
    A->>T: Entrega el código por un canal seguro
    T->>E: Instala el .msi y enrola con el código
    E-->>P: El equipo queda «Activo» y «En línea»
```

## 2. Entrar al panel

1. Abre la aplicación web e inicia sesión con tu cuenta de administrador, en la misma pantalla
   «Iniciar sesión» que usan los estudiantes.
2. El panel muestra el menú «GESTIÓN DE ACCESO» con **Salas**, **Equipos**, **Accesos** y **Usuarios**,
   y la nota «Entorno administrativo» · «Acciones auditadas».
3. Para salir, toca el botón con tus iniciales y elige «Salir».

Las pantallas de administración solo se abren con rol de administrador. Si un estudiante intenta
abrirlas, vuelve a su Inicio.

La primera cuenta de administrador se crea con el CLI ([sección 8.2](#82-crear-un-administrador)).
Después, un administrador puede dar el rol a otra cuenta desde **Usuarios**
([sección 7](#7-usuarios)).

## 3. Salas

Menú **Salas**: «Organiza los espacios y su ubicación en el campus.». Muestra los indicadores «Salas
registradas», «Bloques / edificios» y «Equipos asignados», y la tabla «Todas las salas».

### 3.1 Crear una sala

1. Toca **«Nueva sala»** (si todavía no hay salas, **«Crear primera sala»**).
2. Completa «Nombre de sala» (obligatorio, único, máximo 80 caracteres) y, si quieres, «Bloque /
   edificio» (máximo 80 caracteres).
3. Toca **«Guardar»**.
4. Aparece «La sala se registró correctamente.».

| Mensaje | Qué hacer |
|---|---|
| «El nombre de la sala es obligatorio. Ingresa un nombre para continuar.» | Escribe un nombre. |
| «Ya existe una sala con este nombre. Ingresa un nombre diferente.» | Usa otro nombre: los nombres son únicos. |
| «El servicio no está disponible temporalmente. Tus datos se conservaron en el formulario.» | Espera y vuelve a guardar. |
| «No hay conexión con el servicio. Tus datos se conservaron en el formulario; puedes intentarlo nuevamente.» | Revisa la conexión y vuelve a guardar. |

### 3.2 Editar una sala

> **Limitación de esta versión.** El botón **«Editar»** abre el formulario, pero la edición está en
> «Modo demostración»: los cambios solo se ven en tu pantalla hasta recargarla y **no se guardan**
> («Cambios aplicados en esta demostración. La API todavía no permite guardar ediciones de salas.»).
> Para corregir una sala, pide el cambio al equipo técnico.

## 4. Equipos

Menú **Equipos**: «Consulta y administra los computadores registrados.».

- **Indicadores:** «Total de equipos», «Activos», «Pendientes» y «Deshabilitados».
- **Filtros:** «Sala» y «Estado» («Activo», «Pendiente de enrolamiento» o «Deshabilitado»).
- **Tabla:** Equipo · Sala · Estado · Conexión · Modo · Último contacto · Acciones.

### 4.1 Estado administrativo y conexión

Son dos cosas distintas:

| Estado | Significado |
|---|---|
| «Pendiente de enrolamiento» | El equipo existe pero TI aún no lo enroló. No muestra QR. |
| «Activo» | Enrolado y habilitado: muestra QR y registra accesos. |
| «Deshabilitado» | No muestra QR ni acepta accesos, aunque esté encendido. |

| Conexión | Significado |
|---|---|
| «En línea» | Su último contacto con el servidor fue hace 2 minutos o menos. |
| «Desconectado» | Lleva más de 2 minutos sin comunicarse (apagado, sin red o sin la aplicación abierta). |

Un equipo puede estar «Activo» y «Desconectado» (por ejemplo, apagado por la noche).

### 4.2 Acciones rápidas por fila

- **Botón de modo** («Pasivo» o «Kiosco»): cambia el modo del equipo.
- **«Ver / editar»:** abre el detalle ([sección 5](#5-detalle-de-un-equipo-modo-enrolamiento-y-estado)).
- **«Deshabilitar»** (si está activo) o **«Activar»** (si está deshabilitado). Un equipo pendiente
  muestra «Requiere enrolamiento».

Si la acción sale bien aparece «Cambios guardados» · «El equipo <equipo> se actualizó
correctamente.»; si falla, «No se pudo completar la acción».

> **Alta de equipos.** En esta versión el panel no tiene un botón para crear equipos. Los equipos del
> piloto se cargan con los datos iniciales que prepara el equipo técnico. Para agregar un equipo
> nuevo, pídelo al equipo técnico indicando su código (por ejemplo, `LAB3-PC12`) y su sala.

## 5. Detalle de un equipo: modo, enrolamiento y estado

En **Equipos**, toca **«Ver / editar»**. El título es el código del equipo y se muestran «Código»,
«Estado», «Conexión», «Último contacto», «Enrolado» y «Versión de la app». **«Volver a equipos»**
regresa a la lista.

### 5.1 Sala y modo

1. Elige la «Sala asignada».
2. Elige el «Modo de funcionamiento»:

   | Modo | Comportamiento en el equipo | Cuándo usarlo |
   |---|---|---|
   | Pasivo | «Pasivo: registra los accesos sin bloquear el equipo.» El estudiante puede omitir el QR. | Salas de uso libre o mientras se mide la adopción. |
   | Kiosco | «Kiosco: pantalla completa hasta que un estudiante inicie sesión.» | Salas donde todo uso debe quedar registrado. |

3. Toca **«Guardar cambios»**.
4. Aparece «Cambios guardados. El equipo aplicará el nuevo modo en su próximo latido (≤ 60 s).».

El equipo aplica el modo **en hasta 65 segundos**, sin reinstalar nada. No hace falta ir al equipo.

### 5.2 Generar el código de enrolamiento

El código es la llave de un solo uso con la que TI da de alta el equipo.

1. Toca **«Generar código de enrolamiento»**. El panel advierte: «Entrega el código únicamente al
   personal de TI. Es de un solo uso, vence a las 24 h y no se puede volver a ver.».
2. Se muestra el «Código de enrolamiento» con «Este código se muestra una sola vez» y la fecha en que
   vence.
3. Toca **«Copiar código»** y entrégalo a TI por un canal seguro (en persona o por un mensaje
   directo, nunca en un grupo, una captura ni un correo masivo).
4. Toca **«Ya guardé el código»** para cerrar.

**Reglas del código:**

- Sirve **una sola vez** y vence a las **24 horas**.
- **Generar otro invalida el anterior.** Si lo pierdes, genera uno nuevo.
- No se puede generar para un equipo deshabilitado: «Habilita el equipo para generar un código de
  enrolamiento.».

### 5.3 Revocar la clave del equipo

Úsalo si el equipo se reemplazó, se reinstaló Windows o sospechas que su identidad está comprometida.

1. Toca **«Revocar clave»**.
2. Confirma en «¿Revocar la clave del equipo?»: «La clave actual dejará de ser válida. Para volver a
   conectar <equipo>, genera un código nuevo y enrólalo.».
3. Aparece «La clave se revocó. Para volver a conectar el equipo, genera un código nuevo y enrólalo.».

Al revocar la clave se cierra la sesión que el equipo tuviera abierta. Para que vuelva a funcionar,
genera un código nuevo y pide a TI que lo enrole de nuevo.

### 5.4 Deshabilitar o habilitar el equipo

- **«Deshabilitar equipo»:** confirma en «¿Deshabilitar el equipo?». El equipo deja de registrar
  accesos, se cancelan sus QR pendientes y se cierra su sesión abierta. Aparece «El equipo se
  deshabilitó correctamente.».
- **«Habilitar equipo»:** lo devuelve a «Activo». Aparece «El equipo se habilitó correctamente.».

Un equipo que todavía no se enroló no se puede activar: «El equipo todavía no se enrolló, por eso no
se puede activar.».

## 6. Accesos: consulta, exportación y cierre forzado

Menú **Accesos** (título «Historial de accesos»): «Consulta sesiones de computadores con filtros y
gestiona cierres forzados autorizados.».

### 6.1 Consultar

1. Completa los filtros que necesites: «Estudiante», «Sala», «Código de equipo», «Estado» («Solo
   activas» o «Solo cerradas»), «Fecha desde» y «Fecha hasta».
2. Toca **«Aplicar filtros»**. Para volver a la lista completa, **«Limpiar filtros»**.
3. La tabla «Sesiones registradas» muestra Estudiante · Equipo · Sala · Inicio · Fin · Duración ·
   Estado · Acciones, paginada con «Anterior» y «Siguiente».

Todas las horas son las del servidor, en la zona horaria de la universidad. Una sesión abierta
muestra «En curso» en la duración.

**Motivos de cierre** que puede mostrar una sesión cerrada:

| Motivo en pantalla | Qué pasó |
|---|---|
| «Cerrada desde el equipo» | El estudiante tocó «Cerrar sesión» en el computador. |
| «Cerrada desde la web» | El estudiante tocó «Terminar acceso» en su celular. |
| «Reemplazada por nueva sesión» | El estudiante confirmó en otro equipo, o el equipo generó un QR nuevo. |
| «Inactividad (sin latido)» | El equipo dejó de comunicarse 3 minutos (apagado o sin red). La hora de fin es la del último contacto. |
| «Cierre forzado» | Lo cerró un administrador, o se bloqueó la cuenta, se deshabilitó el equipo o se revocó su clave. |
| «Apagado del equipo» | Windows se apagó con la sesión abierta. |

> **Cómo funciona el filtro «Estudiante».** En la tabla, ese filtro busca parte del nombre o del
> código enmascarado, pero **solo entre las filas de la página que estás viendo** (20 por página). Para
> encontrar a un estudiante entre todos los accesos, acota antes con «Sala», «Código de equipo» o las
> fechas, y revisa las páginas con «Siguiente».

### 6.2 Exportar a CSV

1. Aplica los filtros que quieras exportar.
2. Toca **«Exportar CSV»**. El archivo se descarga: «Archivo <nombre> descargado con éxito.». Si el
   servidor no envía un nombre, se guarda como `accesos.csv`. El archivo viene en UTF-8, así que las
   tildes y las eñes se ven bien al abrirlo en Excel.
3. Si aparece «Nota: El resultado superó el límite y fue truncado por el servidor.», divide la
   consulta en rangos de fechas más cortos y exporta cada uno.

> **El filtro «Estudiante» se comporta distinto al exportar.** El servidor busca ese texto como un
> **correo o un código estudiantil completo y exacto**, porque los datos personales están cifrados y no
> admiten búsquedas parciales (SRS §2.5). Si escribes un nombre o una parte del código, el CSV sale
> vacío. Para exportar los accesos de un estudiante, escribe su correo o su código completo; para
> exportar todo, deja ese campo vacío.

El CSV contiene datos personales. Guárdalo en un lugar con acceso restringido y no lo compartas por
canales abiertos.

### 6.3 Forzar el cierre de una sesión

Úsalo cuando un estudiante dejó la sesión abierta y se fue, o cuando hay que liberar un equipo.

1. En una sesión activa, toca **«Forzar cierre»**.
2. Revisa el diálogo «¿Forzar el cierre de esta sesión?»: «Esta acción es irreversible y queda
   auditada.».
3. Toca **«Forzar cierre»** para confirmar (o **«Cancelar»**).
4. Aparece «Sesión en <equipo> (<estudiante>) cerrada forzadamente con éxito.».

El cierre es inmediato en el servidor. El computador lo detecta en su próximo latido (60 segundos como
máximo) y vuelve a mostrar el QR.

## 7. Usuarios

Menú **Usuarios**: «Busca cuentas, bloquéalas o desbloquéalas, actívalas y cambia su rol.».

### 7.1 Buscar una cuenta

1. En «Buscar por», elige «Correo» o «Código estudiantil».
2. Escribe el dato **completo** y toca **«Buscar»**. «La búsqueda es exacta: escribe el correo o el
   código completo. Una parte no encuentra resultados.».
3. **«Limpiar»** vuelve a la lista completa.

La tabla muestra Usuario · Código · Rol · Estado · Creado · Acciones. Tu propia cuenta aparece marcada
con «Tu cuenta».

### 7.2 Acciones sobre una cuenta

Cada acción pide confirmación. **«Cancelar»** o la tecla Esc cierran el diálogo sin cambios.

| Botón | Qué hace | Mensaje al terminar |
|---|---|---|
| **«Bloquear»** | Corta el acceso de inmediato: se cierran sus sesiones web y su acceso activo en un computador, y no puede iniciar sesión hasta que la desbloquees. | «La cuenta quedó bloqueada.» |
| **«Desbloquear»** | Puede volver a iniciar sesión. Sus sesiones anteriores siguen cerradas. | «La cuenta quedó activa de nuevo.» |
| **«Activar»** | Solo para cuentas «Pendiente de verificación»: las activa sin verificar el correo. | «La cuenta quedó activa.» |
| **«Hacer administrador»** | Da acceso completo al panel. | «El usuario ahora es administrador.» |
| **«Quitar rol»** | Devuelve la cuenta a estudiante; pierde el acceso al panel. | «El usuario ahora es estudiante.» |

**Protecciones:** no puedes bloquear tu propia cuenta ni quitarte el rol de administrador. Antes de
quitar el rol a otro administrador, asegúrate de que quede al menos otro administrador activo.

**Qué ve el estudiante bloqueado:** al iniciar sesión ve el mismo mensaje que con una contraseña
incorrecta (por seguridad no se le informa que está bloqueado). Si tenía un acceso abierto, el
computador lo detecta en su próximo latido y vuelve al QR.

## 8. CLI de administración

Dos comandos para quien administra el servidor, para cuando no se puede usar el panel:

| Comando | Para qué |
|---|---|
| `create-admin` | Crear una cuenta de administrador (por ejemplo, la primera de un entorno nuevo). |
| `block-user` | Bloquear una cuenta desde la consola. |

> **Quién lo usa.** El CLI se conecta directo a la base de datos y necesita las llaves del entorno.
> Lo ejecuta solo el personal técnico autorizado que custodia esos secretos (Backend o Seguridad).
> El administrador del panel normalmente no lo necesita: para el día a día usa **Usuarios**.

### 8.1 Preparación

Se ejecuta desde la carpeta `Backend/` del repositorio, con las dependencias de Python instaladas.
Necesita estas variables de entorno:

| Variable | Para qué | Comandos |
|---|---|---|
| `DATABASE_URL` | Conexión a la base del entorno. | Los dos |
| `SECRET_KEY` | La exige la configuración al arrancar. | Los dos |
| `BLIND_INDEX_KEY` | La **misma** de la API del entorno; con otra no se encuentra la cuenta. | Los dos |
| `DATA_ENC_KEYS` | La **misma** de la API, para cifrar el correo y el nombre. | `create-admin` |
| `ADMIN_PASSWORD` | Contraseña del nuevo administrador (10 a 128 caracteres). | `create-admin` |
| `ADMIN_CLI_EMAIL` | Opcional: el correo, si no se pasa con `--email`. | Los dos |

Los valores son **secretos**: no se escriben en documentos, capturas, chats ni en el historial de la
terminal. En PowerShell, pide la contraseña sin mostrarla:

```powershell
$clave = Read-Host "Contraseña del administrador" -AsSecureString
$env:ADMIN_PASSWORD = [System.Net.NetworkCredential]::new("", $clave).Password
```

Y bórrala al terminar:

```powershell
Remove-Item Env:ADMIN_PASSWORD
```

### 8.2 Crear un administrador

```powershell
python -m tools.admin_cli create-admin --email admin@dominio.edu --nombre "Nombre Apellido"
```

Resultado: `Administrador creado (id <uuid>).` La cuenta queda activa y puede iniciar sesión en la
web. Queda en la auditoría como `cli.create_admin`.

### 8.3 Bloquear una cuenta

```powershell
python -m tools.admin_cli block-user --email estudiante@dominio.edu
```

Resultado, según el caso:

- `Cuenta <uuid> bloqueada: 2 sesiones web revocadas, acceso <uuid> cerrado.`
- `Cuenta <uuid> bloqueada: 0 sesiones web revocadas, sin acceso activo.`
- `Cuenta <uuid> ya estaba bloqueada: 0 sesiones web revocadas, sin acceso activo.`

Tiene el mismo efecto que **«Bloquear»** en el panel y queda en la auditoría como `cli.block_user`.
Se puede repetir sin error. Una página web que la persona tuviera abierta puede seguir mostrando
datos hasta 10 minutos, pero no puede renovar su sesión.

**Precauciones:**

- El CLI **no tiene** un comando para desbloquear: se desbloquea desde **Usuarios** en el panel.
- `block-user` también acepta cuentas de administrador. Antes de bloquear una, comprueba que quede
  otro administrador activo.

### 8.4 Mensajes y códigos de salida

El CLI nunca muestra el correo ni la contraseña, solo identificadores. Salida `0`: terminó bien.

| Mensaje | Salida | Qué hacer |
|---|---|---|
| `ERROR: indica el correo con --email o ADMIN_CLI_EMAIL.` | 2 | Pasa el correo. |
| `ERROR: define BLIND_INDEX_KEY (la misma de la API).` | 2 | Define la variable. |
| `ERROR: define ADMIN_PASSWORD en el entorno.` | 2 | Define la variable. |
| `the following arguments are required: --nombre` | 2 | Agrega `--nombre`. |
| `ERROR: El correo no es válido.` | 1 | Revisa el correo. |
| `ERROR: El nombre debe tener entre 1 y 120 caracteres.` | 1 | Revisa el nombre. |
| `ERROR: La contraseña debe tener entre 10 y 128 caracteres.` | 1 | Usa otra contraseña. |
| `ERROR: Ya existe una cuenta con ese correo.` | 1 | La cuenta ya existe; no se modifica. Para darle el rol, usa **Usuarios**. |
| `ERROR: No existe una cuenta con ese correo.` | 1 | Revisa el correo y que `BLIND_INDEX_KEY` sea la del entorno. |
| Error de Python al conectar | 1 | Revisa `DATABASE_URL` y la red. |

## 9. Reglas del sistema que conviene conocer

| Regla | Detalle | Referencia |
|---|---|---|
| Una sesión por estudiante | Si confirma en otro equipo, la anterior se cierra («Reemplazada por nueva sesión»). | RN-03 |
| Una sesión por equipo | Si el equipo ya tiene una sesión, otro estudiante ve «Equipo en uso». | RN-04 |
| QR de 60 s y un solo uso | El equipo muestra uno nuevo cada 45 s. | RF-QR-01, RN-05 |
| Cierre por inactividad | 3 min sin latido; el servidor revisa cada 30 s, así que puede tardar unos 3 min 30 s. | RN-07 |
| Latido del equipo | Cada 60 s. Cierres remotos y cambios de modo llegan al equipo en hasta 65 s. | RF-SES-06 |
| La hora la fija el servidor | Ninguna hora depende del reloj del PC ni del celular. | RN-01 |
| Equipo «En línea» | Último contacto hace 2 minutos o menos. | SRS §8.9 |
| Contraseña | De 10 a 128 caracteres, sin exigir símbolos. | RF-AUT-10 |
| Bloqueo por intentos | 5 contraseñas fallidas seguidas bloquean el inicio de sesión 15 min. Se libera solo. | SEC-09 |
| Código de enrolamiento | Un solo uso, 24 h, se muestra una vez; generar otro invalida el anterior. | BE-13 |

## 10. Atender a un estudiante: mensajes y qué hacer

| El estudiante dice o ve | Causa | Qué hacer |
|---|---|---|
| «Acceso bloqueado temporalmente.» | 5 contraseñas fallidas seguidas. | Esperar 15 minutos; no requiere acción del administrador. |
| «No pudimos iniciar sesión.» y está seguro de su contraseña | Puede estar bloqueado por un administrador, o el correo está mal escrito. | Búscalo en **Usuarios** por correo o código exacto y revisa su estado. |
| Olvidó su contraseña | En esta versión no se envían correos, así que la recuperación por código no funciona. | Ver [limitaciones](#11-limitaciones-conocidas-de-esta-versión). |
| «Equipo en uso» y nadie está en el equipo | La sesión anterior quedó abierta. | Fuerza el cierre en **Accesos** o espera el cierre por inactividad si el equipo está apagado. |
| «Equipo deshabilitado» | El equipo está deshabilitado. | Habilítalo en el detalle del equipo, si corresponde. |
| «QR vencido» o «QR ya utilizado» | QR de más de 60 s o ya usado. | Escanear el QR nuevo del equipo. |
| El equipo muestra «QR no disponible» | El equipo no se comunica con el servidor. | Revisa la red de la sala; si persiste, avisa a TI. |
| Cambié el modo y el equipo no cambió | El equipo lo aplica en su próximo latido. | Esperar hasta 65 s. |
| El equipo muestra la tarjeta «Equipo en modo pasivo» y no el QR | Alguien tocó «Omitir» en un equipo pasivo; el QR queda pausado. | Tocar **«Registrar acceso»** en la tarjeta o en el icono de la bandeja. |
| El equipo muestra «Equipo no disponible» al abrir | El equipo no está enrolado o se abrió con otra cuenta de Windows. | Avisar a TI (ver el [manual de TI](manual-ti.md)). |
| Exporté el CSV filtrando por estudiante y salió vacío | Al exportar, el filtro exige el correo o el código completos. | Escribir el correo o el código exactos, o dejar el campo vacío. |
| El primer acceso del día tarda | El servidor se suspende tras 15 min sin tráfico y tarda en despertar. | Esperar y reintentar. |

## 11. Limitaciones conocidas de esta versión

| # | Limitación | Alternativa |
|---|---|---|
| L-1 | **No hay recuperación de contraseña por correo.** La universidad aún no entrega el dominio de correo (PEND-02), así que el sistema no envía códigos. | Si un estudiante olvida su contraseña, escálalo al equipo técnico. No hay en esta versión una función del panel para restablecerla. |
| L-2 | **La edición de salas no se guarda** (modo demostración). | Pedir el cambio al equipo técnico. |
| L-3 | **El panel no crea equipos.** | Los equipos se cargan con los datos iniciales; pedir altas al equipo técnico. |
| L-4 | **El modo kiosco no es un bloqueo de Windows.** Alt+Tab, la tecla Windows y Ctrl+Alt+Supr siguen funcionando. | El personal de la sala mantiene el control físico. Detalle en el [manual de TI](manual-ti.md). |
| L-5 | **Fail-open del kiosco.** Si el servidor no responde 3 minutos, el kiosco libera el equipo y ese uso no queda registrado. | Es intencional, para no dejar salas inutilizables. Se vuelve a bloquear al recuperar la conexión. |
| L-6 | **Primer acceso lento** tras 15 min sin tráfico (plan gratuito de Render). | En horario de salas un servicio externo mantiene la API despierta. |
| L-7 | **Política de retención de datos pendiente** (PEND-05). | Los accesos se conservan hasta que la universidad defina la política. |
| L-8 | **Las listas de salas y equipos muestran hasta 100 registros**, igual que los selectores de sala de los filtros. | Suficiente para el piloto. Con más de 100, filtra por sala o estado; si falta un registro, avisa al equipo técnico. |
| L-9 | **El filtro «Estudiante» de Accesos busca solo en la página visible**, y al exportar exige el correo o el código exactos ([sección 6](#6-accesos-consulta-exportación-y-cierre-forzado)). | Acota con sala, equipo o fechas; para exportar, usa el correo o el código completos. |
| L-10 | **Las pantallas de iniciar sesión y crear cuenta solo tienen tema claro.** El modo oscuro está en las pantallas con sesión. | Ninguna; no afecta el funcionamiento. |

## 12. Buenas prácticas de seguridad

- **Cierra tu sesión** del panel («Salir») al terminar, sobre todo en equipos compartidos.
- **No compartas tu cuenta.** Cada administrador debe tener la suya: la auditoría registra quién hizo
  cada acción.
- Entrega los **códigos de enrolamiento** solo al personal de TI y por un canal directo. Si crees que
  un código se filtró, genera otro: el anterior queda invalidado.
- Usa **«Revocar clave»** si un equipo se da de baja, se reinstala o puede estar comprometido.
- Trata los **CSV exportados** como información personal: acceso restringido y borrado cuando ya no
  se necesiten.
- Mantén **al menos dos administradores activos**, para no quedarte sin acceso si uno se bloquea.

## 13. Anexo: códigos de error de la API

Para soporte técnico. La API responde los errores en formato RFC 9457; el campo `code` no cambia
entre versiones. Si un error se repite, entrega al equipo técnico el `code` y, si aparece, la
cabecera `X-Request-ID`.

| `code` | HTTP | Significado | Qué hacer |
|---|---|---|---|
| `VALIDATION_ERROR` | 422 | Datos inválidos. | Corregir los campos marcados. |
| `AUTH_INVALID_CREDENTIALS` | 401 | Correo o contraseña incorrectos (también si la cuenta no existe o está bloqueada). | Revisar los datos y el estado de la cuenta. |
| `AUTH_ACCOUNT_LOCKED` | 423 | 5 intentos fallidos. | Esperar 15 min. |
| `AUTH_TOKEN_EXPIRED` | 401 | La sesión web venció. | La web renueva sola; si no, iniciar sesión otra vez. |
| `AUTH_CURRENT_PASSWORD_INVALID` | 401 | Contraseña actual incorrecta al cambiarla. | Escribir bien la contraseña actual. |
| `FORBIDDEN` | 403 | Sin permiso para el recurso. | Revisar el rol de la cuenta. |
| `RATE_LIMITED` | 429 | Demasiadas peticiones. | Esperar alrededor de un minuto. |
| `CHALLENGE_NOT_FOUND` | 404 | QR inválido. | Escanear el QR del equipo. |
| `CHALLENGE_EXPIRED` | 410 | QR vencido. | Escanear el QR nuevo. |
| `CHALLENGE_ALREADY_USED` | 409 | QR ya usado. | Escanear el QR nuevo. |
| `MACHINE_BUSY` | 409 | El equipo ya tiene una sesión activa. | Cerrar la sesión del equipo. |
| `MACHINE_DISABLED` | 403 | Equipo deshabilitado. | Habilitarlo o usar otro. |
| `MACHINE_SIGNATURE_INVALID` | 401 | La firma del equipo falta, no es válida o está repetida. | TI: el equipo no está enrolado o se revocó su clave; enrolarlo de nuevo. |
| `MACHINE_CLOCK_SKEW` | 401 | Reloj del equipo desfasado. | La app corrige sola; si persiste, TI ajusta la hora de Windows. |
| `ENROLLMENT_CODE_INVALID` | 401 | Código de enrolamiento inexistente, usado o vencido. | Generar otro. |
| `SESSION_NOT_FOUND` | 404 | La sesión no existe o ya se cerró. | Actualizar la página. |
| `CONFLICT` | 409 | La operación no es posible en el estado actual (por ejemplo, sala con nombre repetido o equipo sin enrolar). | Leer el detalle del mensaje. |
| `INTERNAL_ERROR` | 500 | Error inesperado. | Reintentar; si se repite, avisar con el `X-Request-ID`. |
