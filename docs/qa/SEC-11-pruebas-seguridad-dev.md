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
2. En Render, abre el servicio `internet-cafe` (`internet-cafe-tq03.onrender.com`) → Logs, y revisa la última hora.
3. Busca, una por una, estas palabras: tu correo, `@unipamplona`, `password`, `contraseña`, `Bearer`, `eyJ` (inicio de un JWT), `refresh`, `X-Machine-Key` y el código OTP que recibiste por correo.
4. Lo esperado: ninguna aparece con un valor real. Los eventos deben mostrar solo identificadores (`user_id`, `machine_id`) y motivos (`contrasena_incorrecta`, `origen_no_permitido`).
5. Revisa también que los 403 de CSRF y los 429 del script aparezcan como eventos (`auth.origen`, rate limit), sin el correo en claro.

Si aparece un correo, una contraseña, un token o un código, es un defecto alto.

## 4. Observación: enumeración por bloqueo

Tras 5 contraseñas incorrectas la cuenta se bloquea 15 minutos y el login responde `AUTH_ACCOUNT_LOCKED` (423). Una cuenta que no existe nunca se bloquea, así que con 6 intentos alguien podría saber si un correo está registrado.

No es un defecto: el comportamiento lo exige RF-AUT-06. Lo frena el rate limit por IP y por cuenta, y deja rastro en los logs. Queda como riesgo aceptado, pero depende de que el rate limit por IP funcione, y hoy no funciona (ver sección 5).

## 5. Resultados

### Script automático

Corrido por Wilson Villamizar contra dev (web `internet-cafe-dev.vercel.app`, API `internet-cafe-tq03.onrender.com`).

Corrida del 10/12/2026 (19:58 UTC): 10 comprobaciones, 6 OK, 1 FALLA y 2 AVISO.

- **OK** · Cabeceras de la web: presentes: Content-Security-Policy, X-Frame-Options, X-Content-Type-Options, Strict-Transport-Security
- **OK** · HTTPS obligatorio: http responde 308 hacia https
- **OK** · Cabeceras de la API: presentes: X-Frame-Options, X-Content-Type-Options, Strict-Transport-Security
- **OK** · CSRF con Origin ajeno en /auth/refresh: ajeno → 403 FORBIDDEN; legítimo → 401
- **OK** · CSRF con Origin ajeno en /auth/logout: ajeno → 403 FORBIDDEN; legítimo → 204
- **OK** · CORS con origen ajeno: el origen ajeno no recibe Access-Control-Allow-Origin
- **AVISO** · Enumeración en el login: sin --correo-existente no se puede comparar
- **AVISO** · Enumeración en la recuperación de contraseña: sin --correo-existente no se puede comparar
- **OK** · Credencial provisional retirada (SEC-14): X-Machine-Key no autentica: 401 MACHINE_SIGNATURE_INVALID
- **FALLA** · Rate limit a través de Vercel con X-Forwarded-For falso: 15 intentos sin 429: el límite por IP no actúa o se salta

Enumeración: en la corrida del 02/12, el login con una cuenta real dio la misma respuesta (401) que con una inexistente, con 1 ms de diferencia, así que pasó. La recuperación de contraseña quedó pendiente: esa vez se usó un correo mal escrito (la API respondió 422 por validación, no fue un defecto), y esta corrida se hizo sin cuenta real. El script ahora rechaza correos mal escritos. Para cerrarla hay que correrlo con una cuenta de prueba de dev.

### Defecto: el rate limit por IP del login no funciona en dev

Qué se probó: muchos logins seguidos con correos que no existen. Lo esperado es que desde el intento 11 la API responda 429.

Lo que pasó:

1. 27/11, directo a Render: 10 respuestas 401 y desde el intento 11 responde 429. Funcionaba.
2. 02/12, por Vercel, con y sin `X-Forwarded-For` falso: 15 respuestas 401, ningún 429.
3. 02/12, directo a Render: 10 respuestas 401 y luego 429.
4. 04/12 (revisión del PR), 14 logins sin falsificar `X-Forwarded-For`, por Vercel y directo a Render: los 28 respondieron 401, ningún 429.

Conclusión: por la web nunca bloqueó, y desde el 04/12 tampoco bloquea directo a Render. Hay dos causas posibles:

1. Cambió `RATE_LIMIT_ENABLED` en Render dev después del 02/12.
2. La cadena de `X-Forwarded-For` no tiene los saltos que espera `RATE_LIMIT_SALTOS_WEB=2` (`app/security/limites.py`, función `ip_del_cliente`), y la app toma una IP que cambia en cada petición.

Impacto: el bloqueo por cuenta (RF-AUT-06) sigue funcionando, pero se pueden probar contraseñas contra muchas cuentas y pedir correos de recuperación sin límite. También deja sin freno la enumeración por bloqueo de la sección 4. Severidad propuesta: alta.

Lo corrige Backend en el PR [#380](https://github.com/internet-cafe-org/internet-cafe/pull/380). El 11/12 se repitió la prueba contra dev: 13 logins seguidos dan 401 sin 429 directo a Render (sin `X-Forwarded-For`, y con uno fijo de 1 y de 2 entradas) y por Vercel, mientras que la misma cuenta sí da 429 desde el intento 11. `RATE_LIMIT_ENABLED` está activo; la causa es la segunda: Render agrega sus propios saltos y la posición que usa `ip_del_cliente` cambia en cada petición. El PR permite tomar la IP de una cabecera del borde y agrega un diagnóstico sin IPs para elegirla en dev. El defecto se cierra cuando esta prueba vuelva a dar 429.

### MITM con el `.msi`

<!-- MITM -->Pendiente: la corre Desktop con el `.msi` de prod (OPS-14).

### Revisión de logs

La hace Backend en el panel de Render, junto con el defecto de arriba, porque quien corrió las pruebas no tiene acceso a los logs.
