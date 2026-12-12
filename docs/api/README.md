# Documentación de la API (BE-17)

La documentación de referencia de la API se genera directamente a partir del contrato [Backend/openapi.yaml](../../Backend/openapi.yaml), incluyendo ejemplos de peticiones, respuestas y errores RFC 9457.

## Cómo consultarla

- **Archivo estático (`docs/api/index.html`):** abre [index.html](index.html) en cualquier navegador (no requiere levantar la API).
- **Publicada desde la API en ejecución:**
  - Swagger UI: `GET /docs`
  - ReDoc: `GET /redoc`
  - Contrato en JSON: `GET /contrato/openapi.json`
  - Contrato en YAML: `GET /contrato/openapi.yaml`

> **Solo en `dev` y `test`.** Con `APP_ENV=prod` (o cualquier otro entorno) `/docs`, `/redoc`, `/contrato/openapi.*` y `/openapi.json` responden 404, igual que una ruta que no existe, para no publicar el mapa de la API en producción. Para consultar el contrato de producción usa el archivo estático o el entorno dev.

## Cómo regenerarla tras un cambio en el contrato

Desde `Backend/`:

```bash
python -m tools.generar_docs_api
```

Para comprobar sin modificar archivos si `docs/api/index.html` está al día con `Backend/openapi.yaml`:

```bash
python -m tools.generar_docs_api --check
```
