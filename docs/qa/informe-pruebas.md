# Informe de pruebas (QA-12)

Cobertura, resultados y defectos abiertos del MVP (HU-29).

**Estado: informe parcial al 13/12/2026.** Faltan la aceptación en producción (QA-11, #195) y la
regresión sobre la versión candidata (QA-13, #197). Las dos dependen de que exista una etiqueta
`v*` (OPS-09, #196), y todavía no existe ninguna. Cuando terminen, se actualizan las secciones 2,
3 y 4.

## 1. Cobertura automática

CI de `develop` en `1f04d76` (ejecución `48927819576`), todos los trabajos en verde:

| Capa | Herramienta | Pruebas | Resultado |
|---|---|---|---|
| API (unitarias e integración) | pytest contra PostgreSQL | 1443 | 1440 pasan, 3 omitidas |
| Web | Vitest + MSW | 242 en 22 archivos | todas pasan |
| Escritorio | JUnit | 169 métodos `@Test` | en verde |
| Contrato | oasdiff | — | sin cambios que lo rompan |
| Secretos | gitleaks | historial completo | sin hallazgos |

Ninguna prueba está marcada como `xfail`: los defectos documentados así ya están corregidos.

## 2. Resultados por prueba

| Prueba | Tarea | Entorno | Fecha | Resultado | Fuente |
|---|---|---|---|---|---|
| Pre-aceptación (comprobaciones automáticas) | QA-15 | dev | 03/12 | 9 de 11 | [pre-aceptacion-dev.md](pre-aceptacion-dev.md) |
| Pre-regresión sobre `develop` | QA-13 | dev | 13/12 | 10 de 11 | `regresion-rc.md` (PR #381) |
| Casos negativos de las Debería S4 | QA-21 | CI | 01/12 | 4 defectos, hoy corregidos | `test_qa21_negativos_hu24.py`, `test_qa21_negativos_hu26.py` |
| Carga | BE-19b | dev | — | RNF-REN-03 no cumple; long-poll cumple con reservas | [reporte-carga-dev.md](reporte-carga-dev.md) |
| Seguridad | SEC-11 | dev | 11/12 | 1 defecto en verificación (sección 3) | [SEC-11-pruebas-seguridad-dev.md](SEC-11-pruebas-seguridad-dev.md) |
| Casos manuales E-01 a E-06 | QA-15 | dev | — | pendiente | [pre-aceptacion-dev.md](pre-aceptacion-dev.md) |
| Regresión sobre la versión candidata | QA-13 | — | — | pendiente: no hay etiqueta `v*` | — |
| Aceptación | QA-11 | producción | — | pendiente: producción no está desplegada | — |

## 3. Defectos

### Abiertos

| Defecto | Severidad | Origen | Estado |
|---|---|---|---|
| Dev acepta correos de cualquier dominio en el registro (falta `ALLOWED_EMAIL_DOMAINS` en Render dev) | Alta | QA-15 (D-02) | Abierto; lo tomó Backend |
| El rate limit por IP del login no funciona en dev | Alta | SEC-11 | Corrección fusionada (#380); se cierra cuando la prueba vuelva a dar 429 |
| `/readyz` p95 1,14 s y latido p95 2,1 s, contra una meta de 300 ms | Media | BE-19b | Abierto (RNF-REN-03) |

### Corregidos

| Defecto | Origen | Corrección |
|---|---|---|
| Un estudiante bloqueado confirma un QR con su token vigente | QA-21 | #376 |
| Un administrador degradado conserva el panel | QA-21 | #376 |
| `verify-email` revela si una cuenta ya está verificada | QA-21 | #379 |
| El código de verificación acepta dígitos no ASCII | QA-21 | #379 |
| Dev no corría lo de `develop` | QA-15 (D-01) | Dev ya tiene las rutas de `develop` |

## 4. Criterios de salida

Del [plan de aceptación](plan-aceptacion.md), sección 1:

| Criterio | Estado |
|---|---|
| E-01 a E-06 pasan en el piloto | Pendiente (QA-11) |
| Requisitos Debe con evidencia | Pendiente (QA-11) |
| Cero defectos críticos o altos abiertos | **No se cumple**: 2 altos abiertos (D-02 y el rate limit por IP) |
| Tiempos de la sección 5 del plan | Pendiente (QA-11) |

## 5. Observaciones

- De las 3 pruebas omitidas de la API, dos tienen una marca `skip` cuyo motivo dice "aún no está en
  develop" (BE-20 y BE-14, en `test_admin_endpoints.py`). Si esas funciones ya están, las pruebas no
  se están ejecutando.
- La API de dev informa la versión 0.2.1 aunque corre código posterior.

## 6. Falta para cerrarlo

1. Resultados de QA-11 y QA-13.
2. Estado de los defectos abiertos en esa fecha.
3. Totales de la CI sobre la etiqueta de la versión candidata.
