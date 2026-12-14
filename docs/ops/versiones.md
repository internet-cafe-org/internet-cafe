# Versiones de producción y respaldo (OPS-09)

Producción solo se despliega desde una etiqueta `v*` que apunte a un commit de `main` (QA-17).
Este documento explica cómo sacar una versión (`v1.0.0-beta`, `v1.0.0-rc.N` y `v1.0.0`) y cómo
respaldar la base después de desplegarla.

| Versión | Cuándo | Condición | Tarea |
|---|---|---|---|
| `v1.0.0-beta` | Mar 1/12 | Dependencias de OPS-12 cerradas | OPS-12 |
| `v1.0.0-rc.1` | Jue 3/12 en la noche | QA-11 sin defectos **críticos ni altos** abiertos | OPS-09 |
| `v1.0.0-rc.2` | Vie 4/12 a las 14:00 | Solo si hubo correcciones después de `rc.1` | OPS-09 |
| `v1.0.0` | Lun 7/12 | La última RC con la regresión en verde (QA-13), más cambios que solo tocan `docs/` y `.md` | OPS-15 |

Cada despliegue a `prod` lo aprueba el **PO o el SM** en el environment `prod`.

## 1. Llevar `develop` a `main`

`main` solo recibe lo que ya está en `develop`. No tiene commits propios.

1. Abrir un PR con **base `main`** y **compare `develop`**, titulado `release: v1.0.0-rc.1` (o la
   versión que toque).
2. Esperar `ci-ok` en verde y la aprobación de un compañero.
3. Fusionar con **Create a merge commit**, no con *Squash* ni *Rebase*. Así `main` conserva la
   historia de `develop`, y el siguiente PR de `develop` a `main` no tiene conflictos.

Para `v1.0.0` (OPS-15), revisar antes que lo nuevo en `develop` desde la última RC solo toque
`docs/` o archivos `.md`:

```bash
git fetch origin
git diff --stat v1.0.0-rc.2 origin/develop    # o la última RC
```

## 2. Crear la etiqueta

Desde el commit de la fusión en `main`:

```bash
git fetch origin
git switch --detach origin/main
git tag -a v1.0.0-rc.1 -m "v1.0.0-rc.1"
git push origin v1.0.0-rc.1
```

La etiqueta dispara dos workflows. Los dos esperan la aprobación del PO o el SM en el
environment `prod`:

- `deploy-prod`: migra, despliega la API en Render, publica la web en Vercel y hace la prueba
  de humo.
- `release-msi`: construye el `.msi` con la URL de prod y lo publica como prerelease
  (ver `release-msi.md`).

Si `deploy-prod` falla, la etiqueta no se mueve ni se borra: se corrige en `develop` y se
saca la siguiente RC.

## 3. Respaldo cifrado (`prod-backup`)

Después de cada despliegue a prod (cada RC y `v1.0.0`):

1. Actions → **prod-backup** → **Run workflow** → en *Use workflow from*, pestaña **Tags**,
   elegir la etiqueta recién desplegada → aprobar el environment `prod`.
2. El workflow hace `pg_dump` del esquema `app`, comprueba que se puede leer, lo cifra con
   `RESPALDO_CLAVE` y lo publica como el artefacto `respaldo-prod-<etiqueta>-<run id>`, que dura
   **1 día**. No borra ni migra nada.
3. Descargar el artefacto y comprobar su SHA-256 (el del log y el de `respaldo-prod.sha256`):

   ```powershell
   (Get-FileHash .\respaldo-prod.dump.enc -Algorithm SHA256).Hash.ToLower()
   ```

4. **Guardarlo fuera de GitHub**, en dos lugares, igual que las llaves de OPS-08 (por ejemplo,
   dos memorias USB que guardan dos personas distintas). El archivo va cifrado; la clave
   `RESPALDO_CLAVE` está en el gestor de contraseñas del equipo, **nunca junto al archivo**.
5. **Borrar el artefacto** de GitHub sin esperar a que venza: en la ejecución, en
   *Artifacts*, el ícono de la papelera.
6. Anotar en el issue de la tarea la etiqueta, la fecha, el SHA-256 y **quién** guarda cada
   copia. No anotar rutas ni claves.

### Restaurar

Solo si hay que volver atrás, con el rol migrador y la misma versión de PostgreSQL que Neon:

```bash
openssl enc -d -aes-256-cbc -pbkdf2 -iter 200000 -in respaldo-prod.dump.enc -out respaldo-prod.dump
# pide la contraseña: la de RESPALDO_CLAVE
pg_restore --dbname="$DATABASE_URL_MIGRATOR" --clean --if-exists --no-owner respaldo-prod.dump
```

Borra el `.dump` descifrado al terminar: trae datos personales cifrados y metadatos de uso.

Para comprobar que un respaldo sirve sin tocar prod, se puede listar su contenido:
`pg_restore --list respaldo-prod.dump`.

## Verificación de OPS-09

- [ ] `v1.0.0-rc.1` apunta a un commit de `main` y QA-11 no dejó defectos críticos ni altos.
- [ ] `deploy-prod` y `release-msi` de `v1.0.0-rc.1` terminaron en verde, aprobados por el PO o el SM.
- [ ] `prod-backup` de `v1.0.0-rc.1` en verde; el archivo está en dos lugares fuera de GitHub y
      el artefacto se borró.
- [ ] Si hubo `rc.2`: lo mismo para `v1.0.0-rc.2`.
- [ ] La evidencia está en el issue #196, sin valores secretos.
