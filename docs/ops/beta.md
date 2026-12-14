# Producción `v1.0.0-beta` (OPS-12)

Guía para dejar producción lista para la aceptación (QA-11): versión `v1.0.0-beta` desplegada,
base recién sembrada con el administrador y los datos del piloto, y los 3 PCs del piloto
enrolados (2 en modo pasivo y 1 en kiosco). Se hace en este orden y en una sola jornada, con TI
presente para los PCs.

| Paso | Quién | Necesita |
|---|---|---|
| 1. Requisitos de prod | Líder de Seguridad y Testing | Checklist de `produccion.md` (OPS-08) |
| 2. `develop` → `main` y etiqueta | Testing | Un compañero que apruebe el PR |
| 3. Despliegue | PO o SM | Aprobar el environment `prod` |
| 4. Reset y semilla | Testing + PO o SM | Escribir `BORRAR-PROD` y aprobar |
| 5. Enrolar los 3 PCs | TI + Testing | Códigos del paso 4 y el `.msi` de la beta |
| 6. Verificación y evidencia | Testing | Un estudiante de prueba con celular |

## 1. Requisitos

Antes de empezar, `produccion.md` §6 tiene que estar completo. En particular:

- Render prod existe y **se reanuda** (Settings → **Resume Web Service**): estaba suspendido
  desde OPS-08.
- El environment `prod` tiene los secretos de `deploy-prod`, `prod-seed` y `prod-reset`,
  incluidos `PILOTO_DATOS_JSON` con la sala y los 3 equipos reales (PEND-07), `CODIGOS_CLAVE` y
  `RESPALDO_CLAVE`.
- El JSON del piloto ya pasó la validación local, sin tocar la base:

  ```bash
  cd Backend
  python -m tools.seed_piloto --datos piloto.json --solo-validar
  ```

  En el JSON, dos equipos van con `"modo": "pasivo"` y uno con `"modo": "kiosco"` (plantilla en
  `Backend/tools/datos/piloto.ejemplo.json`).

## 2. Llevar `develop` a `main` y crear la etiqueta

1. PR con base `main` y compare `develop`, titulado `release: v1.0.0-beta`. Con `ci-ok` en verde y
   la aprobación de un compañero, fusionar con **Create a merge commit** (no *Squash*).
2. Etiquetar el commit de la fusión:

   ```bash
   git fetch origin
   git switch --detach origin/main
   git tag -a v1.0.0-beta -m "v1.0.0-beta"
   git push origin v1.0.0-beta
   ```

`docs/ops/versiones.md` (OPS-09) tiene el detalle y sirve igual para las versiones candidatas.

## 3. Despliegue

La etiqueta dispara `deploy-prod` (API y web) y `release-msi` (instalador). El PO o el SM los
aprueban en Actions. Esperar a que los dos terminen en verde:

- `deploy-prod`: `/healthz` y `/readyz` de Render prod en 200 y la web de prod en 200.
- `release-msi`: prerelease `v1.0.0-beta` en GitHub Releases con el `.msi` y su `.sha256`.

## 4. Reset y semilla

Deja la base de prod vacía, migrada y sembrada. La primera vez no hay datos que perder, pero
el workflow igual hace el respaldo antes de borrar.

1. Actions → **prod-reset** → **Run workflow** → *Use workflow from*: pestaña **Tags**,
   `v1.0.0-beta`.
2. `confirmar`: `BORRAR-PROD`. `generar_codigos`: **marcado**.
3. El PO o el SM aprueban los dos jobs (`reset` y `seed`).
4. Al terminar, descargar el artefacto `codigos-enrolamiento-prod` (dura 1 día) y descifrarlo:

   ```bash
   openssl enc -d -aes-256-cbc -pbkdf2 -iter 200000 -in codigos.txt.enc -out codigos.txt
   # pide la contraseña: la de CODIGOS_CLAVE
   ```

   Cada línea trae el código del equipo y su código de enrolamiento. Los códigos vencen en
   **24 h**: el paso 5 tiene que ser el mismo día o el siguiente.

La semilla crea el administrador inicial con `SEED_ADMIN_EMAIL` y `SEED_ADMIN_PASSWORD`. Si hace
falta otro administrador, se usa `admin-cli` (`create-admin`) desde la misma etiqueta.

## 5. Enrolar los 3 PCs del piloto

En cada PC, con TI y siguiendo el [manual de TI](../manuales/manual-ti.md):

1. Descargar el `.msi` de la release `v1.0.0-beta`, comprobar su SHA-256 e instalarlo
   (ver `release-msi.md`, *Verificar un instalador descargado*).
2. Iniciar sesión en Windows con **la cuenta de uso diario** del equipo. Abrir **Terminal
   (Administrador)** sin cambiar de cuenta y ejecutar:

   ```powershell
   & "C:\Program Files\Internet Cafe Desktop\Internet Cafe Desktop.exe" --enroll
   ```

3. Escribir el código de enrolamiento **de ese equipo** (por su código en `codigos.txt`).
4. Comprobar que quedó enrolado:

   ```powershell
   Test-Path "$env:LOCALAPPDATA\InternetCafe\enrollment.bin"   # True
   ```

5. Registrar el arranque al iniciar sesión, como administrador, desde `desktop/packaging/`:
   `.\Register-Startup.ps1`.
6. Reiniciar sesión y comprobar el modo: los pasivos arrancan en la bandeja del sistema y el
   kiosco en pantalla completa con el QR.

Al terminar con los tres, **borrar `codigos.txt` y `codigos.txt.enc`**. Si un código vence o se
pierde, el administrador genera otro desde el panel web (Equipos → el equipo → *Generar código
de enrolamiento*).

## 6. Verificación y evidencia

- [ ] `v1.0.0-beta` apunta a un commit de `main`; `deploy-prod` y `release-msi` en verde, aprobados
      por el PO o el SM.
- [ ] `prod-reset` y `prod-seed` en verde, con el respaldo previo publicado.
- [ ] El administrador inicial entra a la web de prod y ve la sala con los 3 equipos.
- [ ] Los 3 equipos aparecen «Activo» y «En línea» en el panel: 2 en modo pasivo y 1 en kiosco.
- [ ] Un estudiante de prueba escanea el QR del kiosco, la sesión abre y cierra con "Cerrar
      sesión", y el acceso aparece en la consulta del administrador.
- [ ] Los archivos de códigos se borraron.
- [ ] Se activa el monitoreo de producción (OPS-06, `monitoreo.md`).
- [ ] La evidencia está en el issue #192: enlaces a las ejecuciones y capturas del panel, **sin**
      correos, códigos, claves ni datos de estudiantes.

## Si algo falla

| Síntoma | Qué hacer |
|---|---|
| `deploy-prod` falla en "Verificar que la etiqueta sale de main" | La etiqueta no está en `main`: borrarla (`git push origin :refs/tags/v1.0.0-beta`), fusionar el PR de `develop` a `main` y volver a etiquetar. |
| `prod-seed` dice que el JSON tiene `REEMPLAZAR` | Actualizar el secret `PILOTO_DATOS_JSON` con los datos reales y correr **prod-seed** (no hace falta repetir el reset). |
| El enrolamiento responde "código inválido" | Ya se usó o venció: generar otro en el panel web. |
| El PC no aparece activo después de enrolar | Revisar que el `.msi` sea el de la beta (apunta a Render prod) y que el PC tenga salida a Internet por HTTPS. Ver la sección de problemas del manual de TI. |
