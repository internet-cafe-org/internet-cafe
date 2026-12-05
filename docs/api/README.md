# Documentación de la API (BE-17)

La documentación de referencia de la API se genera directamente a partir del contrato [Backend/openapi.yaml](../../Backend/openapi.yaml), incluyendo ejemplos de peticiones, respuestas y errores RFC 9457.

## Cómo consultarla

- **Archivo estático (`docs/api/index.html`):** abre [index.html](index.html) en cualquier navegador (no requiere levantar la API).
- **Publicada desde la API en ejecución:**
  - Swagger UI: `GET /docs`
  - ReDoc: `GET /redoc`
  - Contrato en JSON: `GET /contrato/openapi.json`
  - Contrato en YAML: `GET /contrato/openapi.yaml`

## Cómo regenerarla tras un cambio en el contrato

Desde `Backend/`:

```bash
python -m tools.generar_docs_api
```

Para comprobar sin modificar archivos si `docs/api/index.html` está al día con `Backend/openapi.yaml`:

```bash
python -m tools.generar_docs_api --check
```
