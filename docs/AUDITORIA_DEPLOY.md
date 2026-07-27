# 🔒 Auditoría de subida a producción — Azure Reports LinkTic

Registro de la primera puesta en producción (Render) para trazabilidad.

## Resumen
| Campo | Valor |
|---|---|
| Sistema | Azure Reports LinkTic (FastAPI, local-first) |
| Repositorio | https://github.com/JimmyCantor16/azure-reports-linktic (rama `master`) |
| Plataforma | Render.com — **Web Service** (plan Free) |
| Modo en producción | **EJEMPLO** (sin `az`, sin secretos en el servidor) |
| Commit de despliegue | `0ff0df5` — "listo para Render como Web Service" |

## Cambios introducidos para producción
1. **`render.yaml`** (Blueprint): define el Web Service Python, plan free,
   `buildCommand: pip install -r requirements.txt`,
   `startCommand: cd backend && uvicorn main:app --host 0.0.0.0 --port $PORT`.
2. **`backend/main.py`** — el middleware `solo_local` (bloqueo anti DNS-rebind) se
   **relaja SOLO cuando existe la variable `RENDER`**. En una máquina local sigue
   siendo *local-only* por defecto (filosofía Ripor intacta).

## Revisión de seguridad ✅
- **Cero secretos versionados**: `.gitignore` excluye `secretos/`, `azure.txt`,
  `.env`, `*.key`, `*.db`, `.venv`. Clon limpio verificado: 0 archivos sensibles.
- **Sin credenciales en el servidor**: la clave de Azure vive en la carpeta local
  del usuario (`%LOCALAPPDATA%\AzureReportsLinkTic\secretos`), que NO se sube. En
  Render no existe → el sistema corre en **modo ejemplo** (datos de muestra).
- **`az` ausente en Render**: `azure_arm.az_status()` y `construir_reporte()`
  atrapan toda excepción (incluido `FileNotFoundError` por falta de `az`) y caen a
  modo ejemplo. No hay 500s.
- **Superficie pública**: solo lectura de datos de ejemplo + un chat que reordena
  el tablero. No toca Azure ni datos reales de nadie.

## Validación previa (clon limpio, simulando Render)
Se clonó el repo en limpio, se creó venv, `pip install -r requirements.txt`, y se
arrancó con `RENDER=true`. Pruebas con cabecera `Host` remota:

| Petición | Resultado |
|---|---|
| `GET /` | **200** (no 403 pese a Host remoto) |
| `GET /preview/` | **200** |
| `GET /api/status` | **200** (fallback, sin `az`) |
| `POST /api/report` | **200** · `{"fuente":"ejemplo", ...}` |

## Notas operativas
- El **Web Service Free se suspende** tras ~15 min inactivo → primer visitante
  espera ~50 s (arranque en frío). Aceptable para un demo con backend.
- **Rollback**: revertir el commit `0ff0df5` (quita `render.yaml` y la relajación)
  o pausar/eliminar el servicio en Render. Sin efectos en la copia local.
- Para **datos reales**: asignar suscripción + roles a la cuenta (ver
  `SOLICITUD-INFRA.md`) y correr la app LOCALMENTE con `az login`. La versión de
  Render se queda SIEMPRE en modo ejemplo por diseño.
