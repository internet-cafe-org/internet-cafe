# Monitoreo de producción (OPS-06)

Hay tres piezas para producción. Se activan **después** de OPS-12, cuando Render prod deja de
estar suspendido:

| Pieza | Herramienta | Qué hace | Requisito |
|---|---|---|---|
| Pinger | cron-job.org | `GET /healthz` cada 10 min en horario de salas, para que Render no suspenda la API | RNF-DIS-02 |
| Monitor de disponibilidad | El mismo trabajo de cron-job.org | Guarda el historial de respuestas y avisa por correo si falla | RNF-DIS-01 (objetivo 99 %) |
| Alerta de cuota | Workflow `cuota-neon` | Avisa en un issue cuando el uso estimado de Neon llega al 70 % | RNF-OPE-01, backlog R2-9 |

Solo producción tiene pinger: dev se suspende (SRS §13.1). Ninguna pieza necesita secretos de
la API: `/healthz` es público, no consulta la base y no gasta cuota de Neon.

## 1. Pinger y monitor (cron-job.org)

El SRS (§7.3) pide un pinger **externo**: un autoping desde la API muere con ella. Se usa
cron-job.org porque es gratis, permite elegir horas y días y avisa por correo si falla.

1. Crear la cuenta con el correo del proyecto (el que ya tiene Backend para Render y Neon).
2. **Create cronjob:**
   - **Title:** `internet-cafe prod healthz`
   - **URL:** `https://internet-cafe-backend-prod.onrender.com/healthz`
   - **Execution schedule → Custom:** minutos `0,10,20,30,40,50`; horas `6-21`; días de la
     semana de lunes a sábado. Zona horaria `America/Bogota`. Así cubre de 6:00 a 21:50.
   - **Advanced → Request method:** `GET`; **timeout:** 30 s (el arranque en frío de Render
     tarda).
   - **Notifications:** avisar si falla y cuando se recupere. Configurar **2 fallos seguidos**
     antes de avisar, para no alertar por un arranque en frío.
3. Guardar y pulsar **Test run**: debe responder `200` con `{"status":"ok","service":"backend"}`.

**Horario de salas.** 6:00 a 22:00 de lunes a sábado es el supuesto de este documento. Si TI
confirma otro horario, cambiar solo las horas y los días del trabajo. Fuera de ese horario la
API se suspende a los 15 min y el primer acceso tarda (limitación L-6 del manual del
administrador).

**Horas de Render.** 16 h × 6 días ≈ 415 h al mes, por debajo de las 750 h gratuitas del
workspace (RNF-OPE-01). No apuntar el pinger a dev: las horas se comparten.

**Disponibilidad (RNF-DIS-01).** El historial del trabajo (**History**) muestra cada respuesta.
Para el informe mensual: respuestas `200` ÷ total de ejecuciones del mes. Las fallas que
coinciden con un despliegue de `deploy-prod` se anotan aparte.

## 2. Alerta de cuota de Neon (`cuota-neon`)

El workflow corre todos los días a las 8:00 y también a mano (Actions → cuota-neon → Run
workflow). Lee el proyecto `internet-cafe-prod` con la API de Neon y estima el uso del periodo:

- **Cómputo:** el proyecto está fijo en 0,25 CU (OPS-02), así que
  CU-h = horas activas × 0,25. El límite es de 100 CU-h al mes.
- **Almacenamiento:** el tamaño que informa Neon frente a 0,5 GB.

Si cualquiera de los dos llega al **70 %**, abre el issue **"[ALERTA] Cuota de Neon de
producción"**, o comenta en él si ya está abierto. Si la API de Neon falla, el workflow queda en
rojo y GitHub avisa por correo a quien lo programó.

**Es una estimación.** Neon dice que estas cifras no son de facturación, y el plan gratuito no
tiene un endpoint de consumo. El panel de Neon (**Billing → Usage**) es la fuente de verdad: se
sigue revisando una vez por semana (RNF-OPE-02).

### Configuración (una sola vez)

La carga el líder de Seguridad y Testing en **Settings → Environments → New environment**
`monitoreo`:

1. **Sin revisores obligatorios.** El workflow corre solo; con revisores nunca correría.
2. **Deployment branches:** solo `develop` (la rama por defecto, que es donde corre un
   `schedule`).
3. Secretos y variables:

| Nombre | Tipo | Valor |
|---|---|---|
| `NEON_API_KEY` | secret | Clave de la API de Neon, **limitada al proyecto `internet-cafe-prod`** si la consola lo permite |
| `NEON_PROJECT_ID` | variable | Id del proyecto `internet-cafe-prod` (Settings → General en Neon) |

No reutilizar la clave con la que se crearon los proyectos (OPS-02): esa sirve para toda la
cuenta. La clave nunca se imprime: el workflow solo muestra cifras de uso.

### Qué hacer si salta la alerta

1. Abrir el panel de Neon y confirmar el uso real.
2. Si es cómputo: revisar que nadie corrió pruebas de carga contra prod (solo van en dev) y que
   la tarea periódica (BE-09b) no consulte la base sin actividad.
3. Avisar al PO y al líder de Backend en el issue. Cerrar el issue cuando empiece el periodo
   nuevo o el uso baje.

## Verificación

- [ ] El trabajo de cron-job.org responde `200` en **Test run** y tiene el horario de salas.
- [ ] Las notificaciones de fallo llegan al correo del proyecto.
- [ ] El environment `monitoreo` tiene `NEON_API_KEY` y `NEON_PROJECT_ID`.
- [ ] Una ejecución manual de `cuota-neon` termina en verde y muestra el porcentaje.
- [ ] La evidencia (capturas sin valores secretos) está en el issue #194.
