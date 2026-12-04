# SEC-11 · Pruebas de seguridad en dev

Historia HU-29 (issue #187). Se prueban en el entorno dev las defensas de la API, la web y el programa de escritorio antes de la versión candidata. Dependen de SEC-14 (credencial retirada) y BE-21 (endurecimiento de la API).

Son seis frentes. Cinco se prueban con un script automático y dos (MITM y logs) se hacen a mano; el rate limit y la enumeración también los cubre el script.

## 1. Pruebas automáticas

El script `Backend/tools/sec11_pruebas_dev.py` ataca dev desde fuera, como lo haría cualquiera en internet. No modifica datos: solo intenta cosas que deberían fallar.

Qué revisa:

1. Que la web y la API envíen las cabeceras de seguridad (CSP, `X-Frame-Options`, `nosniff`, HSTS).
2. Que la web por `http://` redirija a `https://`.
3. CSRF: que `/auth/refresh` y `/auth/logout` rechacen un `Origin` ajeno con 403 y acepten el de la web.
4. CORS: que un origen ajeno no reciba permiso.
5. Enumeración: que el login y la recuperación de contraseña respondan igual (y en un tiempo parecido) con un correo que existe y con uno que no.
6. Credencial retirada: que `X-Machine-Key` ya no autentique a un equipo (401 `MACHINE_SIGNATURE_INVALID`).
7. Rate limit a través de Vercel: que el login devuelva 429 aunque cada intento falsifique `X-Forwarded-For`.

Cómo correrlo, desde la carpeta `Backend`:

```powershell
python -m tools.sec11_pruebas_dev --correo-existente TU_CORREO_DE_DEV --salida informe-sec11.md
```

Usa tu propia cuenta de dev. El script hace solo 3 intentos fallidos con ella, así que no la bloquea (el bloqueo llega a los 5). Al final tu IP queda frenada un minuto en el login por la prueba de rate limit; es lo esperado.

El mismo script corre en la CI contra la API local (`tests/integration/test_sec11_pruebas_dev.py`). Esa prueba también comprueba que el script detecta una defensa apagada, para que un informe en verde signifique algo.

## 2. MITM con el `.msi` instalado (manual)

Objetivo: comprobar que alguien en la misma red no puede leer ni alterar lo que el equipo envía a la API.

Qué se espera:

- El programa usa el almacén de certificados de su propio Java, no el de Windows. Aunque el certificado del atacante se instale en Windows, el programa no confía en él y la conexión falla.
- Además, cada petición va firmada (RFC 9421) con un nonce de un solo uso. Aunque alguien lograra leerla, al alterarla o repetirla la API responde 401.

Pasos:

1. En un PC de prueba con el `.msi` instalado y enrolado, instala mitmproxy 10.2 o superior (https://mitmproxy.org). Cierra el programa de escritorio antes de seguir.
2. Abre una terminal como administrador y ejecuta `mitmweb --mode local`. Esto intercepta el tráfico de todo el PC; en la página de mitmweb escribe `onrender` en el filtro para ver solo el de la API.
3. Instala el certificado de mitmproxy en Windows (entra a `http://mitm.it` desde el navegador y sigue las instrucciones). Esto simula a un atacante que logró instalar su certificado.
4. Abre el programa de escritorio. Lo esperado: no conecta con la API y muestra la pantalla sin conexión. En mitmweb se ven errores de TLS y ninguna petición en claro.
5. Cierra mitmproxy y abre el programa otra vez: debe volver a conectar solo.
6. Al terminar, quita el certificado de mitmproxy de Windows (`certmgr.msc` → Entidades de certificación raíz de confianza → borrar "mitmproxy").

Si en el paso 4 el programa sí conecta y en mitmweb se ven las peticiones en claro, es un defecto alto: abrir un issue `tipo:defecto` y avisar a Desktop.

## 3. Revisión de logs (manual)

Objetivo: comprobar que los logs de dev no guardan datos personales ni secretos (SRS §12.7).

Pasos:

1. Corre primero el script de la sección 1 y usa la app un rato (registro, login, escaneo de un QR, cerrar sesión), para que haya actividad en los logs.
2. En Render, abre el servicio `internet-cafe-backend-dev` → Logs, y revisa la última hora.
3. Busca, una por una, estas palabras: tu correo, `@unipamplona`, `password`, `contraseña`, `Bearer`, `eyJ` (inicio de un JWT), `refresh`, `X-Machine-Key` y el código OTP que recibiste por correo.
4. Lo esperado: ninguna aparece con un valor real. Los eventos deben mostrar solo identificadores (`user_id`, `machine_id`) y motivos (`contrasena_incorrecta`, `origen_no_permitido`).
5. Revisa también que los 403 de CSRF y los 429 del script aparezcan como eventos (`auth.origen`, rate limit), sin el correo en claro.

Si aparece un correo, una contraseña, un token o un código, es un defecto alto.

## 4. Observación: enumeración por bloqueo

Tras 5 contraseñas incorrectas la cuenta se bloquea 15 minutos y el login responde `AUTH_ACCOUNT_LOCKED` (423). Una cuenta que no existe nunca se bloquea, así que con 6 intentos alguien podría saber si un correo está registrado.

No es un defecto: el comportamiento lo exige RF-AUT-06. Lo frena el rate limit por IP y por cuenta, y deja rastro en los logs. Queda como riesgo aceptado.

## 5. Resultados

Llenar al terminar las pruebas en dev:

- Fecha y quién las corrió:
- Informe del script (pegar `informe-sec11.md`):
- MITM con el `.msi`: pasó / falló, con lo observado:
- Revisión de logs: pasó / falló, con lo observado:
- Defectos abiertos (número de issue):
