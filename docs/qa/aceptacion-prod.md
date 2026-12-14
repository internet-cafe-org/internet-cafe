# Aceptación en producción (QA-11)

Resultados de la ejecución del [plan de aceptación](plan-aceptacion.md) (QA-08) en producción.
Historia HU-29. Issue #195.

**Estado: pendiente de ejecución.**

| Dato | Valor |
|---|---|
| Versión | `v1.0.0-beta` |
| Commit de `main` | |
| Fecha | |
| Estudiantes participantes (mínimo 10) | iOS: / Android: |

No se registran contraseñas, códigos de enrolamiento, tokens ni datos personales.

## 1. Antes de empezar

- [ ] `v1.0.0-beta` desplegada y verificada (`docs/ops/beta.md`, sección 6)
- [ ] PC-A y PC-B en modo pasivo y PC-C en kiosco (E-05 necesita PC-C sin la aplicación)
- [ ] Al menos 10 estudiantes: 5 con iOS (Safari) y 5 con Android (Chrome)
- [ ] Administrador de prod disponible
- [ ] Teléfono que grabe a 60 fps y cronómetro
- [ ] Acceso al log de la aplicación en cada PC
- [ ] Revisado qué historias de las desviaciones quedaron cerradas (plan, sección 3)

## 2. Resultados por paso

Resultado: pasa, falla o bloqueado.

### E-01 · Primer uso (registro)

| Paso | Acción | Resultado esperado | Equipo | Navegador | Resultado | Evidencia | Defecto |
|---|---|---|---|---|---|---|---|
| E-01 · 1 | Abrir la web en el celular e ir a "Crear una cuenta" | Formulario con correo, código, nombre, contraseña y aceptación del tratamiento de datos | | | | | |
| E-01 · 2 | Enviar con un correo de un dominio no permitido | Error de validación; no se crea la cuenta | | | | | |
| E-01 · 3 | Enviar con una contraseña de 9 caracteres | Error de validación por la longitud (10 a 128) | | | | | |
| E-01 · 4 | Enviar sin aceptar el tratamiento de datos | No deja continuar | | | | | |
| E-01 · 5 | Tocar "Crear cuenta" con datos válidos | Sin HU-24: "Registro exitoso. Iniciando sesión automáticamente..." y queda con la sesión web iniciada. Con HU-24: pide el código de 6 dígitos | | | | | |
| E-01 · 6 | Registrar otra vez el mismo correo | Respuesta genérica; no revela que el correo existe y no crea otra cuenta | | | | | |

### E-02 · Registro de acceso habitual

| Paso | Acción | Resultado esperado | Equipo | Navegador | Resultado | Evidencia | Defecto |
|---|---|---|---|---|---|---|---|
| E-02 · 1 | Mirar el PC | QR con código del equipo, sala y cuenta regresiva; se renueva cada 45 s | | | | | |
| E-02 · 2 | Escanear con la cámara nativa | Abre la web en `/s` con "Confirmar acceso" y los datos del equipo (equipo, código y sala), sin crear la sesión | | | | | |
| E-02 · 3 | Tocar "Confirmar" | "Acceso confirmado" y "Tu acceso se registró correctamente." | | | | | |
| E-02 · 4 | Mirar el PC | En menos de 1 s (sección 5): nombre, código enmascarado (nunca el completo ni el correo), hora de inicio y cronómetro. Con HU-11: los últimos 5 accesos | | | | | |
| E-02 · 5 | Repetir en PC-C (kiosco) | Antes de confirmar, la ventana ocupa la pantalla y no se cierra con Alt+F4; después de confirmar el equipo queda libre | | | | | |
| E-02 · 6 | Escanear un QR con más de 60 s | "QR vencido" y "Este código QR venció. Escanea el código nuevo que aparece en el equipo."; no se crea sesión | | | | | |
| E-02 · 7 | Escanear un QR que ya usó otra persona | "QR ya utilizado" y "Este código QR ya fue utilizado. Escanea el código nuevo del equipo."; no se crea sesión | | | | | |

### E-03 · Cambio de equipo

| Paso | Acción | Resultado esperado | Equipo | Navegador | Resultado | Evidencia | Defecto |
|---|---|---|---|---|---|---|---|
| E-03 · 1 | Escanear el QR de PC-B | La vista previa muestra "Cambio de sesión activa" y "Tienes una sesión activa en <PC-A>. Al confirmar, se cerrará esa sesión y se iniciará una nueva en este equipo." | | | | | |
| E-03 · 2 | Confirmar | Se abre la sesión en PC-B | | | | | |
| E-03 · 3 | Mirar PC-A | Vuelve al QR en 65 s o menos (sección 5) | | | | | |
| E-03 · 4 | Revisar el historial en la web | La sesión de PC-A aparece cerrada | | | | | |

### E-04 · Cierre

| Paso | Acción | Resultado esperado | Equipo | Navegador | Resultado | Evidencia | Defecto |
|---|---|---|---|---|---|---|---|
| E-04 · 1 | En PC-A, tocar "Cerrar sesión" | El PC vuelve al QR; en la web la sesión queda cerrada | | | | | |
| E-04 · 2 | Abrir otra sesión y cerrarla desde la web con "Terminar acceso" | El PC vuelve al QR en 65 s o menos; "Terminar acceso" no cierra la sesión web | | | | | |
| E-04 · 2b | En el perfil, tocar "Cerrar sesión web" teniendo un acceso activo | La web pide iniciar sesión de nuevo, pero el acceso en el PC sigue abierto ("Cerrar sesión web no termina el acceso que pueda seguir activo en un computador.") | | | | | |
| E-04 · 3 | Abrir otra sesión en PC-B y apagar Windows normalmente | Con HU-34: la sesión queda cerrada con motivo `machine_shutdown` | | | | | |
| E-04 · 4 | Abrir otra sesión en PC-B y desconectar la red (o cortar la energía) | La sesión se cierra sola en unos 3 min (hasta unos 3 min 30 s) y su hora de fin es la del último latido | | | | | |

### E-05 · Alta de equipos

| Paso | Acción | Resultado esperado | Equipo | Navegador | Resultado | Evidencia | Defecto |
|---|---|---|---|---|---|---|---|
| E-05 · 1 | Crear el equipo en el panel con su sala y modo kiosco | Aparece en la lista como pendiente de enrolamiento | | | | | |
| E-05 · 2 | Generar el código de enrolamiento | Se muestra una sola vez; vence en 24 h | | | | | |
| E-05 · 3 | Instalar el `.msi` en PC-C e ingresar el código | El equipo pasa a activo y muestra el QR en modo kiosco | | | | | |
| E-05 · 4 | Ingresar otra vez el mismo código en otro PC | Lo rechaza (código ya usado) | | | | | |
| E-05 · 5 | Cambiar el modo de PC-C a pasivo desde el panel | El PC lo aplica en 65 s o menos sin reinstalar | | | | | |
| E-05 · 6 | Revisar la auditoría | Cada acción del administrador quedó registrada, sin datos personales | | | | | |

### E-06 · Consulta (y exportación)

| Paso | Acción | Resultado esperado | Equipo | Navegador | Resultado | Evidencia | Defecto |
|---|---|---|---|---|---|---|---|
| E-06 · 1 | Filtrar los accesos por sala y por rango de fechas | Solo aparecen las sesiones de esa sala y ese rango | | | | | |
| E-06 · 2 | Filtrar por un estudiante con su correo exacto | Aparecen sus sesiones; una búsqueda parcial no devuelve resultados | | | | | |
| E-06 · 3 | Con HU-33: exportar a CSV | CSV en UTF-8 con BOM, separado por comas, con las columnas del RF-ADM-06 y horas en la zona de la universidad | | | | | |

## 3. Tiempos (20 corridas en caliente)

Confirmar → tablero: cuadros del video ÷ 60. Escaneo → tablero: segundos.

| Corrida | Cuadros | Confirmar → tablero (s) | Escaneo → tablero (s) |
|---|---|---|---|
| 1 | | | |
| 2 | | | |
| 3 | | | |
| 4 | | | |
| 5 | | | |
| 6 | | | |
| 7 | | | |
| 8 | | | |
| 9 | | | |
| 10 | | | |
| 11 | | | |
| 12 | | | |
| 13 | | | |
| 14 | | | |
| 15 | | | |
| 16 | | | |
| 17 | | | |
| 18 | | | |
| 19 | | | |
| 20 | | | |

| Métrica | Meta | Medido | Cumple |
|---|---|---|---|
| p95 confirmar → tablero (valor 19 ordenado) | ≤ 1 s | | |
| Mediana escaneo → tablero (promedio de 10 y 11) | ≤ 10 s | | |
| Cierre remoto o cambio de modo → PC | ≤ 65 s | | |
| Cierre por inactividad | hasta 3 min 30 s | | |

## 4. Defectos

| Issue | Caso y paso | Severidad | Estado |
|---|---|---|---|
| | | | |

## 5. Criterios de salida

- [ ] E-01 a E-06 pasan
- [ ] Todos los requisitos Debe de los escenarios tienen evidencia
- [ ] Cero defectos críticos o altos abiertos
- [ ] Se cumplen los tiempos
