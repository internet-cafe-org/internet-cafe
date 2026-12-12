# Pre-aceptación en dev (QA-15)

Ensayo en dev del [plan de aceptación](plan-aceptacion.md) (QA-08) antes de la aceptación en
producción (QA-11). Historia HU-29. Los casos y los criterios son los del plan; aquí solo se
registran los resultados y los defectos.

| Dato | Valor |
|---|---|
| API | `https://internet-cafe-tq03.onrender.com` (versión 0.2.1) |
| Web | `https://internet-cafe-dev.vercel.app` |
| Fecha | 03/12/2026 |
| Comprobaciones automáticas | `python -m tools.pre_aceptacion_dev` (desde `Backend/`) |

No se registran contraseñas, códigos de enrolamiento, tokens ni datos personales. Las cuentas de
prueba de dev se crean con la semilla (`dev-seed`, [despliegue-dev.md](../ops/despliegue-dev.md)).

## 1. Comprobaciones automáticas

La herramienta cubre lo que no necesita cuenta, celular ni equipo enrolado. No usa credenciales
y no crea datos: cada registro de prueba lleva un correo `.invalid` y otro dato inválido, así
que la API siempre lo rechaza. Termina con código 1 si alguna comprobación falla.

Resultado del 03/12/2026:

| Id | Caso | Comprobación | Resultado | Detalle |
|---|---|---|---|---|
| API-01 | Entorno | La API de dev responde /healthz | pasa | HTTP 200 |
| API-02 | Entorno | La API de dev llega a la base (/readyz) | pasa | HTTP 200; base de datos: connected |
| API-03 | Entorno | Dev tiene las rutas de develop | falla | versión 0.2.1; faltan /api/v1/admin/users, /api/v1/admin/users/{user_id} |
| API-04 | E-02 | /me sin token responde 401 | pasa | HTTP 401 (se espera 401) |
| API-05 | E-05, E-06 | El panel sin token responde 401 | pasa | HTTP 401 (se espera 401) |
| API-06 | E-02 | Un latido sin firma del equipo responde 401 | pasa | HTTP 401 (se espera 401) |
| API-07 | E-04 | /auth/refresh rechaza un origen ajeno (403) | pasa | HTTP 403 (se espera 403) |
| E01-2 | E-01 · 2 | El registro rechaza un dominio no permitido | falla | HTTP 422; campos con error: body.password |
| E01-3 | E-01 · 3 | El registro rechaza una contraseña de 9 caracteres | pasa | HTTP 422; campos con error: body.password |
| E01-4 | E-01 · 4 | El registro exige aceptar el tratamiento de datos | pasa | HTTP 422; campos con error: body.privacy_consent |
| WEB-01 | E-01, E-02 | La web de dev sirve sus rutas | pasa | 4 rutas responden HTML |

**9 de 11 pasan.** Las dos fallas son los defectos D-01 y D-02.

## 2. Casos manuales

Se ejecutan en el orden del plan (sección 4) con los equipos y personas de la sección 2. Una fila
por paso con la plantilla de la sección 6 del plan. Estado al 03/12/2026:

| Caso | Pasos | Resultado | Nota |
|---|---|---|---|
| E-01 · Primer uso | 1, 5, 6 | pendiente | Los pasos 2 a 4 están en la sección 1 |
| E-02 · Acceso habitual | 1 a 7 | pendiente | Necesita PC-A y PC-C enrolados en dev |
| E-03 · Cambio de equipo | 1 a 4 | pendiente | |
| E-04 · Cierre | 1 a 4 | pendiente | |
| E-05 · Alta de equipos | 1 a 6 | pendiente | |
| E-06 · Consulta | 1 a 3 | pendiente | |
| Historial del estudiante | — | pendiente | E-03 · 4 y E-04 · 1 |
| Bloqueo de usuario (RN-12) | — | bloqueado | D-01: dev no tiene `/admin/users` |

## 3. Defectos

Severidad según la sección 7 del plan.

| Id | Severidad | Caso | Esperado | Obtenido | Evidencia |
|---|---|---|---|---|---|
| D-01 | Alta | Entorno; RN-12 | Dev corre lo fusionado en `develop` | Dev corre la versión 0.2.1, sin `/admin/users` (RF-ADM-08, RN-12). `deploy-dev.yml` solo se dispara con un push a `main`, que no cambia desde el 27/10, y no tiene ninguna ejecución. Lo nuevo de `develop` no se puede pre-aceptar | API-03 |
| D-02 | Alta | E-01 · 2 | El registro rechaza un correo de un dominio no permitido | La API acepta el dominio `.invalid`: solo marca la contraseña. Con `ALLOWED_EMAIL_DOMAINS` vacío, `_correo_institucional` no valida el dominio. Falta configurarlo en el servicio de Render de dev | E01-2 |

Ninguno de los dos está en el código de la API: D-01 es del flujo de despliegue y D-02 de la
configuración de dev. Se reportan a Operaciones.

## 4. Cómo repetirlo

```bash
cd Backend
python -m tools.pre_aceptacion_dev
python -m tools.pre_aceptacion_dev --api https://<api> --web https://<web>
```

La primera petición puede tardar hasta un minuto si Render tenía el servicio suspendido. Las filas
que imprime se pegan en la sección 1 con la fecha de la corrida.
