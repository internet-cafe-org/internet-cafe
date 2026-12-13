# Regresión sobre la versión candidata (QA-13)

Regresión final antes de la entrega (HU-29). El backlog la pide sobre la versión candidata
`v1.0.0-rc.1`, que crea OPS-09 (#196).

**Estado: pre-regresión sobre `develop`.** Al 13/12/2026 no existe ninguna etiqueta `v*`, y OPS-09
y QA-11 (#195) siguen abiertas. Para no esperar sin evidencia, esta hoja corre la regresión sobre
el último commit de `develop`, que es el código del que saldría la versión candidata. Cuando la
etiqueta exista, se repite la sección 5 sobre ella y se cierra QA-13.

| Dato | Valor |
|---|---|
| Código probado | `develop` en `1f04d76` (PR #378) |
| CI | ejecución `48927819576` del workflow `ci` |
| API de dev | `https://internet-cafe-tq03.onrender.com` |
| Web de dev | `https://internet-cafe-dev.vercel.app` |
| Fecha | 13/12/2026 |

## 1. Pruebas automáticas (CI)

| Trabajo | Resultado | Detalle |
|---|---|---|
| backend (lint + pruebas) | pasa | ruff sin observaciones; 1440 pruebas pasan, 3 omitidas |
| frontend (lint + pruebas) | pasa | 242 pruebas en 22 archivos |
| escritorio (JUnit) | pasa | 169 métodos `@Test` |
| contrato (oasdiff) | pasa | sin cambios que rompan el contrato |
| alembic (una sola cabeza) | pasa | una sola cabeza de migraciones |
| secretos (gitleaks) | pasa | sin secretos en el historial |
| ci-ok | pasa | todos los anteriores en verde |

Ninguna prueba queda marcada como `xfail`: los defectos que se documentaron así ya están corregidos
(sección 3).

## 2. Comprobaciones contra dev

`python -m tools.pre_aceptacion_dev` (QA-15), corrida del 13/12/2026:

| Id | Caso | Comprobación | Resultado | Detalle |
|---|---|---|---|---|
| API-01 | Entorno | La API de dev responde /healthz | pasa | HTTP 200 |
| API-02 | Entorno | La API de dev llega a la base (/readyz) | pasa | HTTP 200; base de datos: connected |
| API-03 | Entorno | Dev tiene las rutas de develop | pasa | versión 0.2.1; están las 8 rutas |
| API-04 | E-02 | /me sin token responde 401 | pasa | HTTP 401 (se espera 401) |
| API-05 | E-05, E-06 | El panel sin token responde 401 | pasa | HTTP 401 (se espera 401) |
| API-06 | E-02 | Un latido sin firma del equipo responde 401 | pasa | HTTP 401 (se espera 401) |
| API-07 | E-04 | /auth/refresh rechaza un origen ajeno (403) | pasa | HTTP 403 (se espera 403) |
| E01-2 | E-01 · 2 | El registro rechaza un dominio no permitido | falla | HTTP 422; campos con error: body.password |
| E01-3 | E-01 · 3 | El registro rechaza una contraseña de 9 caracteres | pasa | HTTP 422; campos con error: body.password |
| E01-4 | E-01 · 4 | El registro exige aceptar el tratamiento de datos | pasa | HTTP 422; campos con error: body.privacy_consent |
| WEB-01 | E-01, E-02 | La web de dev sirve sus rutas | pasa | 4 rutas responden HTML |

**10 de 11 pasan.** La versión que informa la API sigue siendo 0.2.1, pero ya tiene las rutas de
`develop`.

## 3. Defectos reportados antes

| Defecto | Origen | Estado | Cómo se verificó |
|---|---|---|---|
| Un estudiante bloqueado confirma un QR con su token vigente | QA-21 | Corregido (#376) | `test_estudiante_bloqueado_no_confirma_un_qr_con_su_token_vigente` pasa en la CI |
| Un administrador degradado conserva el panel | QA-21 | Corregido (#376) | `test_admin_degradado_pierde_el_acceso_al_panel` pasa en la CI |
| `verify-email` revela si una cuenta ya está verificada | QA-21 | Corregido (#379) | `test_verificar_cuenta_ya_verificada_no_revela_que_existe` pasa en la CI |
| El código de verificación acepta dígitos no ASCII | QA-21 | Corregido (#379) | `test_codigo_mal_formado_se_rechaza_sin_contar_intento` pasa en la CI |
| D-01: dev no corría lo de `develop` | QA-15 | Corregido | API-03 pasa |
| D-02: dev acepta correos de cualquier dominio | QA-15 | **Abierto** | E01-2 falla: falta `ALLOWED_EMAIL_DOMAINS` en Render dev |

## 4. Observaciones

- De las 3 pruebas omitidas, dos tienen una marca `skip` cuyo motivo dice que la función "aún no
  está en develop": BE-20 (`create-admin` y `block-user`) y BE-14 (filtro por estudiante exacto),
  en `Backend/tests/integration/test_admin_endpoints.py`. Conviene que sus responsables revisen si
  el motivo sigue vigente; si ya no lo está, esas pruebas no se están ejecutando.
- La API de dev informa la versión 0.2.1 aunque ya corre código posterior. No afecta las pruebas,
  pero confunde al comparar versiones.

## 5. Pendiente sobre la versión candidata

Cuando exista `v1.0.0-rc.1`:

1. Revisar que la CI de la etiqueta esté en verde (mismos trabajos de la sección 1).
2. Correr `python -m tools.pre_aceptacion_dev` contra el entorno donde se despliegue la etiqueta.
3. Comparar con esta hoja: cualquier diferencia es un defecto nuevo.
4. Actualizar el estado de D-02 y registrar el resultado aquí.

## 6. Cómo repetirlo

```bash
gh run list --branch develop --workflow ci --limit 1
cd Backend
python -m tools.pre_aceptacion_dev
```
