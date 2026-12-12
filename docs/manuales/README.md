# Manuales de usuario

Manuales del **Sistema de Registro de Acceso a Equipos por QR** (SRS-IC-001), versión `v1.0.0`.
Los redacta el Scrum Master (SM-01, HU-40) con los insumos de los equipos (HU-35) y los valida
Testing en la regresión (QA-13). En SM-02 se ajustan con esas observaciones y se publican también en
PDF.

| Manual | PDF | Para quién | Cubre |
|---|---|---|---|
| [Manual del estudiante](manual-estudiante.md) | [PDF](manual-estudiante.pdf) | Estudiantes | Crear la cuenta, iniciar sesión, registrar y terminar el acceso con el QR, historial, perfil, contraseña y privacidad. |
| [Manual del administrador](manual-administrador.md) | [PDF](manual-administrador.pdf) | Administración de las salas | Panel web (salas, equipos, enrolamiento, modos, accesos, exportación, usuarios) y CLI de administración. |
| [Manual de TI](manual-ti.md) | [PDF](manual-ti.pdf) | Personal de TI | Instalación del `.msi`, verificación SHA-256, enrolamiento, arranque automático, modos, kiosco y solución de problemas. |

## Convenciones

- Los textos entre «» son mensajes de la aplicación **tal como aparecen en pantalla**. La prueba
  `Backend/tests/unit/test_manuales.py` comprueba en la CI que cada uno siga existiendo en el código
  de la web (`frontend/src`) o del escritorio (`desktop/src/main`). Si se cambia un texto en la
  aplicación, hay que actualizar el manual en el mismo PR.
- `<equipo>`, `<n>` y similares marcan un dato que cambia en cada caso.
- Los textos entre comillas normales ("...") son de Windows u otros programas.
- Ningún manual contiene datos personales reales, contraseñas, códigos de enrolamiento ni QR.

## Fuentes

| Insumo | Equipo | Tarea |
|---|---|---|
| [`insumos/ui.md`](insumos/ui.md) | UI | UI-13 |
| [`insumos/desktop.md`](insumos/desktop.md) | Desktop | DSK-16 |
| [`insumos/backend.md`](insumos/backend.md) | Backend | BE-22 |
| [`insumos/seguridad.md`](insumos/seguridad.md) | Seguridad | SEC-15 |
| [`insumos/testing.md`](insumos/testing.md) | Testing | QA-19 |

En SM-02 (11 de diciembre de 2026) los manuales se ajustaron además con tres documentos de cierre de
los equipos, contrastados de nuevo con el código de `develop`:

| Documento | Equipo | Qué aportó |
|---|---|---|
| Resumen de funcionamiento y guía de interfaces del escritorio | Desktop | URL de la API y su orden de resolución, archivos de identidad y permisos por SID, modo pasivo minimizado (tarjeta y bandeja), estados de reconexión y fail-open, arranque `ONLOGON` y entorno verificado. |
| Guion de sustentación del equipo de UI y Diseño | UI | Vista previa frente a confirmación del QR, filtros y exportación de Accesos, límites de las listas y limitaciones visuales. |
| Presentación del Backend al Scrum | Backend | Estado del correo (sin dominio ni Resend), cierres de sesión y configuración pendiente de producción. |

Los insumos se contrastaron con el código de `develop` del 2 de diciembre de 2026. Cuando un insumo
y el código no coincidían, se documentó lo que hace el código:

| Tema | Insumo | Estado actual en el código | Cómo queda en los manuales |
|---|---|---|---|
| Pantalla de Usuarios | UI-13: pendiente de diseño. QA-19: bloqueo solo por CLI. | Implementada (ST-UI-03): buscar, bloquear, desbloquear, activar y cambiar rol. | Documentada en el manual del administrador (§7). El CLI queda como alternativa técnica. |
| Menú del administrador | UI-13: Salas, Equipos y Accesos. | Incluye también Usuarios. | Cuatro opciones. |
| Últimos accesos en el PC | QA-19 3.7: pendiente de HU-11. | El tablero muestra los últimos 5 accesos. | Documentado. |
| Verificación de correo y recuperación de contraseña | UI-13 documenta las pantallas. | Producción tiene `REQUIRE_EMAIL_VERIFICATION=false` y no envía correos (PEND-02). | El registro entra directo; la recuperación se documenta como no disponible. |
| Edición de salas | UI-13: modo demostración. | Sigue en modo demostración en la web, aunque la API ya tiene `PATCH /admin/labs/{id}`. | Limitación conocida. |
| Alta de equipos | No se menciona. | La web no tiene un botón para crear equipos (la API sí tiene `POST /admin/machines`). | Limitación conocida: los equipos se cargan con los datos iniciales. |
| Filtro «Estudiante» de Accesos | Manual 1.0: búsqueda exacta por correo o código. | La tabla filtra en el navegador, por parte del nombre o del código enmascarado y solo en la página visible; la exportación envía el texto a la API, que exige correo o código exactos. Con un nombre, el CSV sale vacío. | Documentado en el manual del administrador (§6 y L-9). Conviene un issue para unificar el comportamiento. |
| Listas del panel | No se menciona. | Salas, equipos y el selector de sala piden como máximo 100 registros. | Limitación conocida L-8. |
| TPM | Requisito "opcional". | Solo existe un prototipo; la identidad usa PKCS#12 + DPAPI + NTFS. | El manual de TI indica que el TPM no se usa en `v1.0.0`. |

Los PDF se generan desde el Markdown (mismo contenido, diagramas incluidos). Si se cambia un
manual, hay que regenerar su PDF en el mismo PR para que no queden desalineados.

## Pendiente

1. **Capturas de la versión candidata.** Hoy solo hay capturas reales de Crear cuenta, Iniciar
   sesión y la pantalla de enrolamiento sin permisos (`insumos/capturas/`). Faltan las del inventario
   de UI-13 (sección 5) y de DSK-16 (sección 7), tomadas en la versión candidata y sin datos
   personales, códigos ni QR.
2. **Observaciones de la regresión** (QA-13) con la lista de validación de `insumos/testing.md` §4.
3. ~~**Versión PDF** de los tres manuales.~~ Publicada y regenerada con la versión 1.1; volver a
   generarla tras los ajustes de los puntos 1 y 2.
4. Confirmar con el PO las limitaciones L-1 a L-3 y L-8 a L-10 del manual del administrador por si
   alguna se resuelve antes de `v1.0.0`.
5. **Producción todavía no existe** (OPS-12). Los manuales no citan URLs de ningún entorno; cuando
   exista, revisar que el `.msi` de producción y el panel coincidan con lo descrito.
