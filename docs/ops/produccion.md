# Producción en la nube (OPS-08)

Producción queda **montada sin desplegar** hasta la beta del martes 1/12 (HU-32, OPS-12).
Está separada de dev en los tres proveedores:

| Pieza | dev | prod |
|---|---|---|
| API (Render) | `internet-cafe-backend-dev` (`render.yaml`) | `internet-cafe-backend-prod` (`render.prod.yaml`) |
| Base (Neon) | proyecto `internet-cafe-dev` | proyecto `internet-cafe-prod` |
| Web (Vercel) | proyecto de dev (`frontend/vercel.json`) | segundo proyecto (`frontend/vercel.prod.json`) |
| GitHub | environment `dev`, sin aprobación | environment `prod`, con aprobación del PO o el SM |
| Despliegue | push a `main` (`deploy-dev`) | solo etiquetas `v*` (QA-17) |

Ningún secreto se versiona ni se imprime (SRS §13.3 y RNF-SEG-05). Las cuentas de Render,
Neon y Vercel las tiene Backend con el correo del proyecto; los secretos de GitHub los carga
el líder de Seguridad y Testing (HU-36). Este documento solo nombra los secretos.

## Orden

1. Roles de Neon prod.
2. Llaves de prod y su respaldo cifrado.
3. Servicio de Render prod.
4. Segundo proyecto de Vercel.
5. Environment `prod` de GitHub.
6. Verificación y evidencia en el issue #139.

## 1. Neon prod

El proyecto `internet-cafe-prod` ya existe (OPS-02). Falta crear sus roles:

1. Correr `Backend/db/bootstrap_roles.sql` contra `internet-cafe-prod` como `neondb_owner`,
   tal como explica `Backend/db/README.md`, con contraseñas nuevas, distintas de dev.
2. Guardar las contraseñas de `svc_migrator` y `svc_app` en el gestor de contraseñas del equipo.
3. Con ellas quedan dos URL:
   - `svc_app`: va en `DATABASE_URL` de Render prod.
   - `svc_migrator`: va en el secret `DATABASE_URL_MIGRATOR` del environment `prod` de GitHub.
     Nunca en Render (SRS §12.8).

## 2. Llaves de prod y respaldo cifrado fuera de línea

Las llaves de prod son **distintas** de las de dev. Se generan una sola vez, en un equipo de
confianza y fuera del repositorio:

```bash
cd Backend
python -m tools.generate_keys --out-dir <carpeta temporal fuera del repo>
```

El script crea:

| Archivo | Variable de Render prod |
|---|---|
| `jwt_es256_private.pem` | `JWT_PRIVATE_KEY` (pegar el PEM con saltos de línea reales) |
| `jwt_es256_public.pem` | `JWT_PUBLIC_KEY` |
| `data_enc_keys.json` | `DATA_ENC_KEYS` |
| `blind_index_key.txt` | `BLIND_INDEX_KEY` |

**Respaldo cifrado fuera de línea** (criterio de HU-32). Si se pierden `DATA_ENC_KEYS` o
`BLIND_INDEX_KEY`, los datos personales cifrados de prod no se pueden recuperar.

1. Comprimir la carpeta en un archivo cifrado con AES-256 y una frase de paso larga
   (por ejemplo, 7-Zip con "Encrypt file names" activado).
2. Guardar la frase de paso en el gestor de contraseñas del equipo, **separada** del archivo.
3. Dejar el archivo cifrado en dos ubicaciones fuera de línea y fuera de GitHub (por ejemplo,
   dos memorias USB que guardan dos personas distintas).
4. Borrar la carpeta temporal en claro.
5. Comentar en el issue #139 **quién** guarda cada copia y la fecha, sin rutas ni valores.

## 3. Render prod

1. En Render: **New → Blueprint**, este repositorio y, en **Blueprint Path**, `render.prod.yaml`.
2. Render pide los secretos (`sync: false`). Valores:
   - `DATABASE_URL`: URL de Neon prod con `svc_app`.
   - `JWT_PRIVATE_KEY`, `JWT_PUBLIC_KEY`, `DATA_ENC_KEYS` y `BLIND_INDEX_KEY`: las llaves del paso 2.
   - `ALLOWED_EMAIL_DOMAINS`: dominios institucionales (PEND-06), separados por coma.
   - `OTP_HMAC_KEY`: llave nueva de 64 caracteres hex, distinta de dev
     (`python -c "import secrets; print(secrets.token_hex(32))"`).
   - `SECRET_KEY` la genera Render (`generateValue`).
3. Comprobar que el subdominio asignado sea `internet-cafe-backend-prod.onrender.com`. Si es otro,
   actualizar `PUBLIC_API_BASE_URL` y `ALLOWED_HOSTS` en `render.prod.yaml` y el destino de `frontend/vercel.prod.json`.
   Con `APP_ENV=prod` la API **no arranca** si falta `DATA_ENC_KEYS` (o no es un anillo válido),
   `OTP_HMAC_KEY` o `ALLOWED_HOSTS`; el log dice cuál falta.
4. Crear el deploy hook (Settings → Deploy Hook). Va en el secret `RENDER_DEPLOY_HOOK` del
   environment `prod` de GitHub, nunca en el repositorio.

**Montada sin desplegar.** Render construye el servicio al crear el Blueprint. Ese primer
despliegue solo sirve para verificar que arranca:

1. `GET https://internet-cafe-backend-prod.onrender.com/healthz` responde
   `{"status": "ok", "service": "backend"}`.
2. Después, **suspender** el servicio (Settings → Suspend Web Service) hasta la beta del 1/12.
   Así no consume horas del plan gratuito (SRS §13.4).
3. Las migraciones de prod no se corren a mano: las corre el pipeline de QA-17 con la primera
   etiqueta `v*`.

Valores fijos de prod en `render.prod.yaml`:

| Variable | Valor | Por qué |
|---|---|---|
| `APP_ENV` | `prod` | Desactiva los previews de Vercel en `/auth` |
| `RATE_LIMIT_ENABLED` | `true` | SRS §12.2 |
| `REQUIRE_EMAIL_VERIFICATION` | `false` | MVP sin correo (backlog §4) |
| `plan` | `free`, 1 worker | SRS O-06 y §13.4: costo USD 0 |

## 4. Segundo proyecto de Vercel

1. Crear un proyecto nuevo de Vercel sobre este repositorio, con **Root Directory** `frontend/`
   y nombre `internet-cafe-prod`. El dominio esperado es `https://internet-cafe-prod.vercel.app`;
   si es otro, actualizar `FRONTEND_BASE_URL` en `render.prod.yaml`.
2. En **Settings → Git**, desconectar el repositorio. La web de prod solo se publica con la
   CLI de Vercel desde el pipeline de etiquetas (QA-17), con la configuración de prod:

   ```bash
   vercel deploy --prod --local-config vercel.prod.json
   ```

   `frontend/vercel.prod.json` es igual a `frontend/vercel.json`, salvo que `/api` apunta a
   Render prod. Si cambian las cabeceras de seguridad de `vercel.json`, hay que copiarlas aquí.
3. Generar un token de Vercel con alcance solo para este proyecto. Va en el environment `prod`
   de GitHub (paso 5).

## 5. Environment `prod` de GitHub

En **Settings → Environments → New environment** `prod`:

1. **Required reviewers:** el PO y el Scrum Master (backlog: "aprobación del PO o el SM para
   todo despliegue a producción").
2. **Deployment branches and tags:** solo etiquetas `v*`.
3. Secretos y variables, con los nombres y tipos que leen `deploy-prod.yml` (QA-17) y
   `release-msi.yml` (OPS-14):

| Nombre | Tipo | Valor | Lo usa |
|---|---|---|---|
| `DATABASE_URL_MIGRATOR` | secret | Neon prod con `svc_migrator` | `deploy-prod` |
| `RENDER_DEPLOY_HOOK` | secret | Deploy hook de Render prod | `deploy-prod` |
| `VERCEL_TOKEN` | secret | Token del proyecto de Vercel de prod | `deploy-prod` |
| `VERCEL_ORG_ID` | secret | Id del equipo u organización de Vercel | `deploy-prod` |
| `VERCEL_PROJECT_ID` | secret | Id del proyecto de Vercel de prod | `deploy-prod` |
| `PROD_API_URL` | variable | `https://internet-cafe-backend-prod.onrender.com` (sin `/` final) | `deploy-prod`, `release-msi` |
| `PROD_WEB_URL` | variable | `https://internet-cafe-prod.vercel.app` | `deploy-prod` |
| `PROD_ESPERA_DEPLOY_S` | variable (opcional) | Segundos de espera antes del humo; por defecto 420 | `deploy-prod` |


### Semilla del piloto y workflows manuales (QA-02b, QA-18)

`python -m tools.seed_piloto` carga el administrador, las salas y los equipos reales del piloto
(PEND-07) y puede generar códigos de enrolamiento. Corre con `APP_ENV=dev` (ensayo) o `prod`.
Los datos salen de un JSON (plantilla en `Backend/tools/datos/piloto.ejemplo.json`); mientras tenga
el texto `REEMPLAZAR`, la semilla se niega a correr. Es idempotente y no toca equipos ya enrolados.
Los códigos salen en claro solo en el archivo de `--salida-codigos` y en la base queda su SHA-256.

**Códigos de enrolamiento.** Con `--generar-codigos` cada equipo **pendiente** recibe exactamente
**un** código nuevo; los equipos ya enrolados no reciben ninguno. Antes de crearlo, la semilla
invalida (`used_at`) los códigos anteriores sin usar de ese equipo, igual que BE-13
(`POST /admin/machines/{id}/enrollment-code`). Por eso, después de cualquier número de corridas,
cada equipo pendiente tiene un solo código vigente: el del **último** archivo de códigos. Los
archivos de corridas anteriores dejan de servir. Si hay más de 50 equipos pendientes, la semilla se
niega a generar códigos. Sin `--generar-codigos` no se crea ni se invalida ningún código.

**Administrador.** Si `SEED_ADMIN_EMAIL` ya existe en la base, la semilla no crea otro usuario: le
**restablece la contraseña** con `SEED_ADMIN_PASSWORD` y lo deja como **admin activo**, aunque antes
fuera estudiante o estuviera suspendido. Es intencional (sirve para recuperar el acceso del
administrador), pero hay que tenerlo en cuenta: **repetir la semilla restablece la contraseña del
admin con `SEED_ADMIN_PASSWORD`**. Si el administrador cambió su contraseña desde la aplicación,
actualiza primero el secret o la perderá en la siguiente corrida.

| Workflow | Entorno | Qué hace |
|---|---|---|
| `prod-seed` | prod | Semilla del piloto: administrador, salas, equipos y, si se piden, códigos de enrolamiento |
| `prod-reset` | prod | Pide escribir `BORRAR-PROD`; respaldo cifrado (`pg_dump`) → vacía el esquema `app` → `alembic upgrade head` → `prod-seed` |
| `prod-backup` | prod | Respaldo cifrado (`pg_dump`) sin borrar nada, después de cada versión (OPS-09, ver `versiones.md`) |
| `admin-cli` | dev o prod | `create-admin` o `block-user` (BE-20) |

**Cómo correrlos en prod:** Actions → el workflow → **Run workflow** → en *Use workflow from*
elegir la pestaña **Tags** y una etiqueta `v*` → aprobar el environment `prod`. La etiqueta
debe incluir estos workflows y **apuntar a un commit de `main`** (igual que `deploy-prod` y
`release-msi`): si no, el workflow falla antes de tocar la base. En dev, `admin-cli` se corre desde una rama.

Además de `DATABASE_URL_MIGRATOR`, el environment `prod` necesita:

| Nombre | Tipo | Valor | Lo usa |
|---|---|---|---|
| `BLIND_INDEX_KEY` | secret | La misma de la API de prod | `prod-seed`, `admin-cli` |
| `DATA_ENC_KEYS` | secret | El mismo anillo de la API de prod | `prod-seed`, `admin-cli` |
| `SEED_ADMIN_EMAIL` | secret | Correo institucional del administrador inicial | `prod-seed` |
| `SEED_ADMIN_PASSWORD` | secret | Contraseña del administrador (10 a 128 caracteres) | `prod-seed`, `admin-cli` (`create-admin`) |
| `PILOTO_DATOS_JSON` | secret | JSON de salas y equipos (PEND-07), **en una sola línea** | `prod-seed` |
| `CODIGOS_CLAVE` | secret | Clave aleatoria de 20 caracteres o más para cifrar los códigos | `prod-seed` |
| `RESPALDO_CLAVE` | secret | Clave aleatoria de 20 caracteres o más, **distinta** de `CODIGOS_CLAVE`, para cifrar el respaldo | `prod-reset`, `prod-backup` |

La plantilla del JSON está en `Backend/tools/datos/piloto.ejemplo.json`; mientras tenga el texto
`REEMPLAZAR`, la semilla se niega a correr. Para validarlo sin tocar la base:
`python -m tools.seed_piloto --datos piloto.json --solo-validar`. La semilla es idempotente y no
toca equipos ya enrolados. Generar los códigos en local:
`python -m tools.seed_piloto --datos piloto.json --generar-codigos --salida-codigos codigos.txt`.

Los códigos de enrolamiento no salen en el log: quedan en el artefacto
`codigos-enrolamiento-prod` (1 día). Para leerlos:

```bash
openssl enc -d -aes-256-cbc -pbkdf2 -iter 200000 -in codigos.txt.enc -out codigos.txt
# pide la contraseña: la de CODIGOS_CLAVE
```

**Respaldo antes del reset.** `prod-reset` hace un `pg_dump` del esquema `app`, comprueba que se
puede leer, lo cifra con `RESPALDO_CLAVE` y lo publica como el artefacto `respaldo-prod-<run id>`
(5 días). Solo después vacía el esquema; si el respaldo falla, no se borra nada. Para recuperarlo,
descarga el artefacto de la ejecución en Actions y, con la misma versión de PostgreSQL que Neon:

```bash
openssl enc -d -aes-256-cbc -pbkdf2 -iter 200000 -in respaldo-prod.dump.enc -out respaldo-prod.dump
# pide la contraseña: la de RESPALDO_CLAVE
pg_restore --dbname="$DATABASE_URL_MIGRATOR" --clean --if-exists --no-owner respaldo-prod.dump
```

Guarda una copia del `.dump.enc` fuera de GitHub antes de que venza el artefacto. Borra el
`.dump` descifrado al terminar: trae datos personales.

En el environment `dev`, `admin-cli` usa `DATABASE_URL_MIGRATOR`, `DEV_BLIND_INDEX_KEY` y, para
`create-admin`, `DEV_DATA_ENC_KEYS` (la de la API de dev) y `DEV_ADMIN_PASSWORD`.

## 6. Verificación

- [ ] Neon prod tiene `svc_migrator` y `svc_app`, con contraseñas distintas de dev.
- [ ] Las llaves de prod son distintas de las de dev, y el respaldo cifrado está en dos
      ubicaciones fuera de línea.
- [ ] Render prod responde `/healthz` y queda suspendido.
- [ ] Render prod tiene `APP_ENV=prod`.
- [ ] El segundo proyecto de Vercel existe, sin despliegues automáticos desde Git.
- [ ] El environment `prod` exige la aprobación del PO o el SM y solo acepta etiquetas `v*`.
- [ ] La evidencia está en el issue #139, sin valores secretos.
