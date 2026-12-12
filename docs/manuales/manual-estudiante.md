# Manual del estudiante

## Sistema de Registro de Acceso a Equipos por QR

| Campo | Valor |
|---|---|
| Documento | Manual del estudiante (aplicación web y equipo de la sala) |
| Versión | 1.1 (ajustada en SM-02 con el funcionamiento verificado de web, escritorio y Backend) |
| Fecha | 11 de diciembre de 2026 |
| Sistema | Registro de acceso a equipos por QR, versión `v1.0.0` |
| Referencia | SRS-IC-001 v1.0 · historia HU-40 |
| Audiencia | Estudiantes que usan los computadores de las salas de la universidad |

**Contenido**

1. [Qué es y para qué sirve](#1-qué-es-y-para-qué-sirve)
2. [Antes de empezar](#2-antes-de-empezar)
3. [Crear tu cuenta](#3-crear-tu-cuenta)
4. [Iniciar sesión](#4-iniciar-sesión)
5. [Registrar el acceso a un equipo](#5-registrar-el-acceso-a-un-equipo)
6. [Mientras usas el equipo](#6-mientras-usas-el-equipo)
7. [Terminar el acceso](#7-terminar-el-acceso)
8. [Inicio, historial y perfil](#8-inicio-historial-y-perfil)
9. [Tu contraseña y la seguridad de tu cuenta](#9-tu-contraseña-y-la-seguridad-de-tu-cuenta)
10. [Tus datos personales](#10-tus-datos-personales)
11. [Mensajes y qué hacer](#11-mensajes-y-qué-hacer)
12. [Preguntas frecuentes](#12-preguntas-frecuentes)
13. [Glosario](#13-glosario)

> **Cómo leer este manual.** Los textos entre «» son los que aparecen en la pantalla, tal cual. Los
> nombres de los botones van en **negrita**. `<equipo>` o `<n>` marcan un dato que cambia en cada caso.

---

## 1. Qué es y para qué sirve

La universidad registra quién usa cada computador de sus salas y durante cuánto tiempo. En lugar de
firmar una planilla, registras tu acceso con el celular:

1. El computador muestra un código QR.
2. Lo escaneas con la cámara de tu celular.
3. Revisas el equipo y la sala, y confirmas.

En menos de un segundo el computador muestra tu nombre y queda registrado el inicio de tu acceso.
Al terminar, cierras la sesión y queda registrada la hora de fin.

**Qué no hace el sistema:** no registra lo que haces dentro del computador (programas, páginas o
archivos). Solo guarda en qué equipo estuviste, cuándo empezaste y cuándo terminaste.

## 2. Antes de empezar

Necesitas:

| Requisito | Detalle |
|---|---|
| Celular con cámara e internet | iPhone con Safari en iOS 16 o superior, o Android 10 o superior con Chrome. |
| Correo institucional | El de la universidad. Otros dominios pueden ser rechazados. |
| Código estudiantil | El de tu matrícula. |

La aplicación web funciona también en un computador de escritorio, pero el registro de acceso está
pensado para el celular, porque es el que escanea el QR.

**Pantallas con sesión.** Cuando inicias sesión, todas las pantallas tienen:

- un menú lateral («MENÚ PRINCIPAL») con **Inicio**, **Historial** y **Perfil**. En el celular se abre
  con el botón de menú y se cierra con la X;
- un botón para cambiar entre «Modo oscuro» y «Modo claro»;
- un botón con tus iniciales que abre tu menú de usuario con la opción «Salir».

## 3. Crear tu cuenta

Solo se hace una vez.

1. Abre la aplicación web y, en la pantalla «Iniciar sesión», toca el enlace «Crear una cuenta».
2. Completa los cuatro campos:

   | Campo | Qué escribir |
   |---|---|
   | Nombre completo | Como aparece en tu matrícula. |
   | Código estudiantil | Tu código estudiantil. |
   | Correo institucional | Tu correo de la universidad. |
   | Contraseña | Entre 10 y 128 caracteres (ver [sección 9](#9-tu-contraseña-y-la-seguridad-de-tu-cuenta)). |

3. Marca la casilla «Autorizo el tratamiento de mis datos personales para gestionar mi registro y el
   acceso a los equipos.». Es obligatoria: sin ella no se crea la cuenta.
4. Toca **«Crear cuenta»**.
5. Aparece «Registro exitoso. Iniciando sesión automáticamente...» y entras a la pantalla Inicio.

![Pantalla Crear cuenta](insumos/capturas/ui-01-registro.png)

**Si algo falta o está mal**, el campo se marca con un mensaje:

| Mensaje | Qué hacer |
|---|---|
| «Ingresa tu nombre completo.» | Escribe tu nombre. |
| «Ingresa tu código estudiantil.» | Escribe tu código. |
| «Ingresa tu correo institucional.» | Escribe tu correo. |
| «Ingresa un correo con formato válido.» | Revisa que el correo esté completo (por ejemplo, sin espacios). |
| «Utiliza el dominio institucional autorizado.» | Usa tu correo de la universidad, no uno personal. |
| «La contraseña debe tener entre 10 y 128 caracteres.» | Usa una contraseña más larga (o más corta, si pasa de 128). |
| «Debes autorizar el tratamiento de datos para continuar.» | Marca la casilla de autorización. |
| «No pudimos completar el registro. Revisa tus datos e inténtalo de nuevo.» | Revisa los datos. Si ya tienes una cuenta con ese correo, inicia sesión en lugar de registrarte. |

> En esta versión la cuenta queda activa al registrarse: no hay que verificar el correo.

## 4. Iniciar sesión

1. En la pantalla «Iniciar sesión», escribe tu correo institucional y tu contraseña.
2. Si quieres ver lo que escribiste, toca el ojo del campo de contraseña («Mostrar contraseña»).
3. Toca **«Iniciar sesión»**.
4. Aparece «Iniciaste sesión correctamente» y la web te lleva a Inicio.

![Pantalla Iniciar sesión](insumos/capturas/ui-02-login.png)

Tu sesión web se renueva sola mientras la uses. Si pasas **7 días** sin usarla, tendrás que iniciar
sesión de nuevo.

| Mensaje | Qué significa | Qué hacer |
|---|---|---|
| «No pudimos iniciar sesión.» · «El correo o la contraseña son incorrectos. Revisa tus datos e inténtalo de nuevo.» | El correo o la contraseña no coinciden. Por seguridad, el mensaje es el mismo si el correo no está registrado. | Revisa los dos datos. |
| «Acceso bloqueado temporalmente.» · «Alcanzaste 5 intentos fallidos. Espera 15 minutos antes de volver a iniciar sesión.» | Fallaste la contraseña 5 veces seguidas. | Espera 15 minutos. Durante el bloqueo ni la contraseña correcta funciona. |
| «No pudimos conectar con el servicio.» · «Inténtalo de nuevo en unos minutos.» | La web no logró comunicarse con el servidor. | Revisa la conexión del celular y vuelve a intentar. |

## 5. Registrar el acceso a un equipo

Este es el uso diario del sistema. Con la sesión web ya iniciada en el celular, solo tienes que
**escanear y confirmar**.

### 5.1 Paso a paso

1. **Busca el QR en el computador.** La pantalla del equipo dice «Escanea este código QR» y muestra el
   código del equipo y la sala. El QR cambia solo cada 45 segundos; debajo verás «Se renueva en» con
   una cuenta regresiva. Según cómo esté configurada la sala, verás una de estas pantallas:

   | Lo que ves | Modo del equipo | Qué hacer |
   |---|---|---|
   | Una ventana «Control de acceso» con el QR, los pasos a la derecha, la marca «Listo para escanear» y el botón «Omitir →». | Pasivo (sala de uso libre) | Escanea el QR. |
   | El QR a pantalla completa con «MODO KIOSCO · ACCESO PRINCIPAL» y «Sin sesión activa». | Kiosco | Escanea el QR: el equipo se desbloquea al confirmar. |
   | Una tarjeta pequeña en la esquina inferior derecha: «Equipo en modo pasivo». | Pasivo, con el QR pausado | Toca **«Registrar acceso»** en la tarjeta para que vuelva a aparecer el QR. |

2. **Escanéalo con la cámara de tu celular.** Abre la app de cámara, apunta al QR y toca el enlace que
   aparece. Se abre la web en la pantalla «Confirmar acceso».
   - Si no tenías sesión web, primero aparece «Iniciar sesión». Inicia sesión y la web continúa con
     el mismo QR, sin volver a escanear, siempre que no haya pasado más de 1 minuto.
3. **Revisa los datos.** Mientras valida verás «Verificando el código QR…». Luego aparecen «Equipo»,
   «Código del equipo» y «Sala». Comprueba que sean los del computador que tienes enfrente. En este
   paso la web solo consulta el equipo: todavía no usa el QR ni registra nada.
4. **Toca «Confirmar».** El botón cambia a «Confirmando…». Ahora sí se usa el QR y se abre tu acceso.
5. **Listo.** Aparece «Acceso confirmado» · «Tu acceso se registró correctamente.». El computador
   muestra tu sesión en menos de un segundo, porque está esperando la confirmación.

> **Cancelar no registra nada.** Si escaneaste el QR pero no quieres usar ese equipo, toca
> **«Cancelar»**. Escanear o ver los datos no crea ningún acceso: «Solo se registra el acceso al
> confirmar. Cancelar no crea un acceso ni cierra tu sesión previa.»

### 5.2 Si ya tenías una sesión en otro equipo

Solo puedes tener **una sesión activa** a la vez. Si olvidaste cerrar la sesión en otro computador,
antes de confirmar verás el aviso «Cambio de sesión activa»: «Tienes una sesión activa en <equipo>. Al
confirmar, se cerrará esa sesión y se iniciará una nueva en este equipo.»

Si confirmas, el sistema cierra la sesión anterior y abre la nueva. Si cancelas, la sesión anterior
sigue igual.

### 5.3 Escanear desde la web (alternativa)

El camino recomendado es la **cámara del celular**. Si prefieres escanear desde el navegador, la web
tiene un escáner propio: se abre con los botones «Escanear código nuevo», «Volver a escanear» o
«Escanear otro equipo» que aparecen cuando una confirmación falla.

1. Si el navegador lo pide, permite el uso de la cámara.
2. Apunta al QR del equipo («Apunta la cámara al código QR que aparece en la pantalla del equipo.»).
3. Al reconocerlo, la web abre «Confirmar acceso».

**Cómo habilitar la cámara si la negaste:**

- **iPhone (Safari):** toca "aA" en la barra de direcciones, elige "Configuración del sitio web",
  abre "Cámara" y selecciona "Permitir".
- **Android (Chrome):** toca el candado junto a la dirección, entra en "Permisos", abre "Cámara" y
  selecciona "Permitir".

| Mensaje | Qué hacer |
|---|---|
| «Permiso de cámara denegado» | Habilita el permiso como se indica arriba y toca «Intentar de nuevo». |
| «No encontramos una cámara» | Usa la cámara del celular. |
| «La cámara está en uso» | Cierra la otra aplicación que usa la cámara. |
| «Navegador no compatible» | Escanea con la app de cámara del celular, que siempre funciona. |
| «Este código no pertenece al sistema.» | Ese QR no es de un equipo de la universidad. Escanea el QR que aparece en el equipo. |

## 6. Mientras usas el equipo

Cuando confirmas, el computador muestra tu **tablero de sesión**:

- «Sesión activa», tu nombre y tu código estudiantil enmascarado (solo se ven algunos dígitos);
- la hora de inicio y un cronómetro con el tiempo de uso;
- «Últimos accesos»: tus 5 accesos anteriores, en cualquier equipo;
- el botón **«Cerrar sesión»**.

El equipo **nunca muestra tu correo**.

**Reglas que conviene saber:**

| Regla | Qué significa para ti |
|---|---|
| Una sesión por estudiante | Si confirmas en otro equipo, la sesión anterior se cierra sola. |
| Una sesión por equipo | Si alguien más ya está en ese equipo, no puedes registrarte en él. |
| La hora la pone el servidor | Las horas de inicio y fin no dependen del reloj del computador ni de tu celular. |
| Cada QR dura 60 segundos y sirve una vez | Si tardas o alguien lo usó antes, escanea el QR nuevo. |

## 7. Terminar el acceso

Cuando termines de usar el computador, **cierra tu acceso** de cualquiera de estas dos formas:

| Desde | Cómo | Qué pasa |
|---|---|---|
| El computador | Toca **«Cerrar sesión»** en el tablero. | La sesión se cierra y el equipo vuelve a mostrar el QR. |
| Tu celular | En Inicio, en «Mi sesión actual», toca **«Terminar acceso»**. | Aparece «Terminaste tu acceso. El equipo volverá a mostrar el QR en hasta 1 minuto.» |

> **Importante: «Cerrar sesión web» no es lo mismo que «Terminar acceso».** Salir de la web (con
> «Salir» o con «Cerrar sesión web» en Perfil) solo cierra la sesión de la web en tu celular. Tu acceso
> al computador sigue abierto: «Cerrar sesión web no termina el acceso que pueda seguir activo en un
> computador.»

**Si te vas sin cerrar.** Si el computador se apaga o pierde la red, el sistema cierra tu sesión solo,
unos **3 minutos** después (puede tardar hasta unos 3 minutos y 30 segundos). La hora de fin que
queda registrada es la del último momento en que el equipo se comunicó, no la del cierre. Aun así,
**cierra siempre tu sesión**: si dejas el equipo encendido, la sesión sigue a tu nombre.

## 8. Inicio, historial y perfil

### 8.1 Inicio

Es la pantalla principal después de iniciar sesión («Bienvenido a tu portal de acceso universitario»):

- **«Mi sesión actual»** (solo si tienes un acceso activo): equipo, sala, fecha y hora de inicio, y el
  botón **«Terminar acceso»**.
- **«¿Cómo registrar un acceso?»**: los tres pasos del registro.
- **«Últimos accesos»**: tus 3 accesos más recientes y el botón **«Ver historial completo»**.

### 8.2 Historial

En el menú, **Historial** muestra todos tus accesos: «Solo se muestran tus propios accesos.»

| Columna | Contenido |
|---|---|
| Equipo y Sala | Dónde estuviste. |
| Inicio y Fin | Fecha y hora, en la zona horaria de la universidad. Un acceso abierto dice «En curso». |
| Duración | Tiempo de uso. Si fue muy corto dice «Menos de 1 min». |

Al final de la lista verás cuántos registros se muestran y el botón **«Cargar más»** para ver los
anteriores.

### 8.3 Perfil

En el menú, **Perfil** («Mi perfil») muestra tu nombre completo, correo institucional y código
estudiantil. Estos datos no se pueden editar desde la web; si alguno está mal, avisa al personal de
la sala.

Desde Perfil también puedes cambiar tu contraseña ([sección 9.2](#92-cambiar-tu-contraseña)) y
cerrar la sesión web.

### 8.4 Salir de la web

Toca el botón con tus iniciales y elige «Salir». Recuerda que esto **no** termina tu acceso en el
computador ([sección 7](#7-terminar-el-acceso)).

## 9. Tu contraseña y la seguridad de tu cuenta

### 9.1 Reglas de la contraseña

- Debe tener **entre 10 y 128 caracteres**.
- No se exigen símbolos ni mayúsculas: puedes usar una frase larga, fácil de recordar para ti y
  difícil de adivinar para otros.
- No la compartas. El acceso a un equipo es personal: «El acceso es personal e intransferible».

### 9.2 Cambiar tu contraseña

1. En el menú, entra a **Perfil**.
2. Escribe «Contraseña actual», «Nueva contraseña» y «Confirmar nueva contraseña».
3. Toca **«Cambiar contraseña»**.
4. Aparece «Contraseña actualizada. Se cerraron tus otras sesiones web; esta sigue abierta.»

| Mensaje | Qué hacer |
|---|---|
| «Completa todos los campos de contraseña.» | Llena los tres campos. |
| «La contraseña debe tener entre 10 y 128 caracteres.» | Ajusta la longitud de la nueva. |
| «Las contraseñas nuevas no coinciden.» | Escribe la misma contraseña nueva en los dos campos. |
| «La nueva contraseña debe ser diferente a la actual.» | Elige una contraseña distinta. |
| «La contraseña actual no es correcta.» | Revisa la contraseña actual. |
| «Demasiados intentos. Espera unos minutos e inténtalo de nuevo.» | Espera unos minutos. |

### 9.3 Bloqueo por intentos fallidos

Si escribes mal la contraseña **5 veces seguidas**, el inicio de sesión se bloquea **15 minutos**. No
hace falta pedir ayuda: espera y vuelve a intentar. Si hay demasiadas peticiones seguidas (al iniciar
sesión o al confirmar un QR), el sistema también frena por un momento; espera alrededor de un minuto.

### 9.4 Si olvidaste tu contraseña

La pantalla «Recuperar contraseña» (enlace «¿Olvidaste tu contraseña?») envía un código de 6 dígitos
al correo. **En esta versión el sistema todavía no envía correos** (la universidad aún no habilita el
dominio de correo), así que el código no llegará. Si olvidaste tu contraseña, acude al personal de la
sala.

### 9.5 Si tu cuenta fue bloqueada por un administrador

Un administrador puede bloquear una cuenta. En ese caso, al iniciar sesión verás el mismo mensaje que
con una contraseña incorrecta, y cualquier acceso que tuvieras abierto se cierra. Acude a la
administración de las salas.

## 10. Tus datos personales

| Qué se guarda | Para qué | Cómo se protege |
|---|---|---|
| Nombre completo, correo institucional y código estudiantil | Identificarte y registrar tus accesos. | Se guardan **cifrados** en la base de datos (AES-256-GCM). Ni quien acceda directamente a la base puede leerlos. |
| Contraseña | Iniciar sesión. | **Nunca** se guarda tal cual: solo una huella irreversible (Argon2id). Nadie, ni los administradores, puede ver tu contraseña. |
| Accesos (equipo, inicio y fin) | Saber quién usó cada equipo y cuándo. | Solo los ves tú (en tu historial) y los administradores. |

Además:

- Solo se piden los datos necesarios para identificarte. Al registrarte debes **autorizar
  expresamente** su tratamiento; el sistema guarda la fecha y hora de tu autorización.
- Toda la comunicación entre tu celular, los equipos y el servidor viaja **cifrada** (HTTPS).
- El computador de la sala solo muestra tu nombre y tu código enmascarado; nunca tu correo.
- El sistema **no** registra lo que haces dentro del computador.

## 11. Mensajes y qué hacer

### 11.1 Al confirmar un acceso

Si la confirmación falla, la pantalla dice «No se registró ningún acceso. Revisa el mensaje para
continuar.». Tu sesión anterior, si tenías una, no cambia.

| Mensaje | Por qué pasa | Qué hacer |
|---|---|---|
| «QR vencido» · «Este código QR venció. Escanea el código nuevo que aparece en el equipo.» | Cada QR dura 60 segundos. | Toca «Escanear código nuevo» o vuelve a escanear el QR que muestra ahora el equipo. |
| «QR ya utilizado» · «Este código QR ya fue utilizado. Escanea el código nuevo del equipo.» | Cada QR sirve una sola vez. | Escanea el QR nuevo. |
| «QR inválido» · «Este código no es válido o no pertenece al sistema. Escanea el QR que aparece en el equipo.» | El código no es de un equipo del sistema o está incompleto. | Escanea el QR que aparece en la pantalla del equipo. |
| «Equipo en uso» · «Este equipo ya tiene una sesión activa. Cierra la sesión en el equipo y vuelve a escanear.» | Otra persona tiene una sesión abierta en ese equipo. | Pide que cierre su sesión, o usa otro equipo. |
| «Equipo deshabilitado» · «Este equipo está deshabilitado. Contacta al personal de soporte o utiliza otro equipo.» | Un administrador deshabilitó el equipo. | Usa otro equipo y avisa al personal. |
| «No pudimos completar el acceso» · «Inténtalo de nuevo en unos minutos o vuelve a escanear el código.» | Otro problema, por ejemplo, de conexión. | Revisa la conexión del celular y vuelve a escanear. |

### 11.2 En la web

| Mensaje | Qué hacer |
|---|---|
| «No pudimos cargar tu información. Revisa tu conexión e inténtalo de nuevo.» | Revisa la conexión y toca «Reintentar». |
| «No pudimos terminar tu acceso. Revisa tu conexión e inténtalo de nuevo.» | Vuelve a intentarlo o cierra la sesión desde el computador. |
| «No pudimos cargar tu historial de accesos. Inténtalo de nuevo.» | Toca «Reintentar». |
| «No encontramos esta página» | La dirección no existe. Toca «Volver al inicio». |

### 11.3 En el computador

| Lo que ves | Qué significa | Qué hacer |
|---|---|---|
| «QR no disponible» · «Se mostrará de nuevo cuando vuelva el servicio.» | El equipo no logra comunicarse con el servidor. | Espera; el equipo reintenta solo. Si sigue así, usa otro equipo. |
| «Reintentando conexión…» o «Fallo prolongado» | El equipo perdió la comunicación con el servidor y reintenta solo. | Espera o usa otro equipo. Si sigue así, avisa al personal de la sala. |
| «Equipo liberado: puedes utilizarlo» con el aviso «Credenciales sin verificar» | Solo en modo kiosco: el servidor no responde desde hace 3 minutos y el equipo se liberó para no dejar la sala sin servicio. Tu uso no queda registrado mientras tanto. | Sigue las indicaciones del personal de la sala. Cuando vuelva el servicio, el equipo mostrará el QR otra vez. |
| La tarjeta «Equipo en modo pasivo» | Alguien tocó «Omitir» y el QR quedó pausado. | Toca **«Registrar acceso»** en la tarjeta. |
| El QR no se deja escanear | — | Acércate a la pantalla (40 a 60 cm) y espera el QR nuevo. |

## 12. Preguntas frecuentes

**¿Tengo que escanear cada vez que uso un computador?**
Sí. Cada acceso se registra con el QR del equipo que vas a usar.

**Escaneé y me pidió iniciar sesión. ¿Perdí el QR?**
No. Al iniciar sesión, la web sigue con el mismo QR, siempre que no haya pasado más de 1 minuto. Si
pasó más, escanea el QR nuevo.

**El primer acceso del día tarda más. ¿Es normal?**
Sí. Si el servidor estuvo un rato sin uso, el primer pedido lo "despierta" y tarda unos segundos más.
Espera y vuelve a intentar.

**Cerré la sesión desde el celular, pero el computador todavía muestra mi tablero.**
Es normal: el equipo se entera en hasta 1 minuto y entonces vuelve al QR. Tu hora de fin ya quedó
registrada.

**¿Puedo tener abiertas dos sesiones en dos equipos?**
No. Al confirmar en un segundo equipo, la sesión del primero se cierra.

**¿Puedo usar el computador de otra persona con su sesión abierta?**
No. El acceso es personal: pide a esa persona que cierre su sesión y registra la tuya.

**¿Quién puede ver mis accesos?**
Tú, en tu historial, y los administradores de las salas.

**¿Puedo cambiar mi nombre, correo o código?**
No desde la web. Acude al personal de la sala.

## 13. Glosario

| Término | Significado |
|---|---|
| Acceso o sesión de acceso | El periodo en que usas un computador, desde que confirmas hasta que cierras. |
| Sesión web | Tu inicio de sesión en la aplicación web del celular. Es distinta del acceso al computador. |
| QR | El código cuadrado que muestra el computador. Dura 60 segundos y sirve una sola vez. |
| Equipo | Cada computador de las salas. Se identifica con un código, por ejemplo, `LAB3-PC12`. |
| Sala | El espacio donde están los equipos. |
| Tablero | La pantalla del computador que muestra tu sesión activa. |
| Código enmascarado | Tu código estudiantil con la mayoría de los dígitos ocultos. |
