# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Idioma

Todo el proyecto está en español: identificadores, claves de datos, comentarios y textos de UI
(`peticion`, `foco`, `kpis`, `grafica_lineas`, `etiqueta`, `valor`, `tabla/filas/columnas`).
Mantén esa convención al agregar código — el contrato de datos entre backend y preview depende
de esos nombres exactos.

## Comandos

```powershell
# Instalar + encender (crea .venv, instala requirements, abre el navegador)
.\"Instalar (Windows).ps1"

# Encender cuando ya existe .venv (equivalente al doble clic en el .bat)
.\.venv\Scripts\python.exe backend\main.py
```

App en `http://127.0.0.1:8788`. No hay tests, linter ni build configurados.

**Importante:** `backend/main.py` hace `import azure_arm` (import plano), así que debe
ejecutarse como script — `python backend\main.py` — para que `backend/` quede en `sys.path`.
`uvicorn backend.main:app` falla salvo que cambies el import.

## Arquitectura

Servidor FastAPI local (solo `127.0.0.1`) que sirve dos UIs y usa **el archivo
`preview/datos.js` como único estado**:

```
frontend/index.html   chat + <iframe src="/preview/">   (una sola página, sin build)
      │ POST /api/report {peticion}
      ▼
backend/main.py       escribe preview/datos.js  →  window.DATOS = {...}
      │                       ▲
      │ azure_arm.construir_reporte(peticion)
      ▼
backend/azure_arm.py  token ARM → Resource Graph + Cost Management  |  fallback a ejemplo
                                                                    │
frontend recarga el iframe con ?t=<timestamp> ──────────────────────┘
```

No hay base de datos ni estado en memoria: cada `/api/report` **sobrescribe `preview/datos.js`**
(archivo generado pero versionado en git) y el frontend fuerza el refresco del iframe con un
cache-buster; el middleware pone `Cache-Control: no-store` en todo `/preview`.

### Contrato del reporte

`construir_reporte()` devuelve un dict que `preview/app.js` renderiza. Las claves con prefijo `_`
(`_fuente`, `_foco`, `_suscripcion`, `_error`) son **metadatos para el chat** y se filtran antes de
escribir `datos.js`. El resto (`titulo`, `descripcion`, `tema`, `secciones`, `kpis`,
`grafica_lineas`, `grafica_barras`, `tabla`) se inyecta en el DOM del preview vía atributos
`data-*` (`data-kpis`, `data-lienzo="lineas"`, `data-tabla-cuerpo`, …). Agregar un widget nuevo
exige tocar **`preview/index.html` (el hueco `data-*`) y `preview/app.js` (el render)** a la vez.

`preview/app.js` no tiene dependencias: dibuja las gráficas como SVG a mano, para que nunca se
vean vacías y el HTML compartido funcione offline.

### Degradación con gracia

`construir_reporte()` **nunca lanza**: si no hay suscripción, o si la llamada a Azure falla,
devuelve `_reporte_ejemplo()` con `_fuente: "ejemplo"` (y `_error` si hubo excepción). El producto
siempre es demostrable. `az_status()` también atrapa todo y devuelve `{logueado: False, ...}`.

Una cuenta "tenant level" (nombre con `tenant level`, o `id == tenantId`) se trata como **sin
suscripción usable** → modo ejemplo, aunque `az account show` funcione.

## Autenticación a Azure

Prioridad en `_get_token()` / `az_status()`:

1. **Service principal** leído de la carpeta de secretos, **fuera del repo**:
   `%LOCALAPPDATA%\AzureReportsLinkTic\secretos\azure.txt` (en Linux/Mac
   `~/.config/azure-reports-linktic/secretos/`), con `AZURE_TENANT_ID`, `AZURE_CLIENT_ID`,
   `AZURE_CLIENT_SECRET`, `AZURE_SUBSCRIPTION_ID`. Token por client-credentials, cacheado.
2. **Sesión interactiva** `az login` → `az account get-access-token`.

`/api/azure/secretos` expone la ruta y **solo los nombres** de las claves presentes, nunca los
valores. La UI insiste en que la clave no se escriba en el chat.

Las llamadas a ARM son `urllib` directo contra `https://management.azure.com` (`_rest()`), sin SDK
de Azure — por eso `requirements.txt` solo tiene fastapi y uvicorn.

## Compartir y publicar

- **`POST /api/compartir`** → `_html_autocontenido()` genera `reportes/reporte-azure.html`
  inlineando CSS, `app.js`, `datos.js` y el logo (como data-URI) mediante **`str.replace` de las
  etiquetas exactas** de `preview/index.html`:
  `<link rel="stylesheet" href="estilos.css" />`, `<script src="datos.js"></script>`,
  `<script src="app.js"></script>`, `src="logo.svg"`. Si cambias esas etiquetas en
  `preview/index.html`, el HTML compartido se rompe en silencio (queda con referencias relativas
  muertas). Ajusta ambos lados.
- **`POST /api/publicar`** → `desplegar_workbook()` hace `PUT` de un Azure Workbook (markdown con
  KPIs + tabla) en el resource group **`rg-reportes-linktic`** (`eastus`), con un GUID nuevo por
  publicación. Requiere **Monitoring Contributor** sobre ese grupo; si falla devuelve
  `{ok: False, mensaje}` en vez de un 500, para que el chat lo muestre como texto.

## Chat → reporte

`interpretar()` en `azure_arm.py` es un matcher determinista de palabras clave en español que
mapea la petición a un `foco` (`costos`, `estado`, `grupos`, `recursos`, `resumen`). `_aplicar_foco()`
cambia título/descripción y **reordena los KPIs** para poner primero lo que pidió el gerente. No hay
LLM en el loop: siempre responde algo.

## Seguridad (filosofía Ripor)

Uvicorn escucha solo en `127.0.0.1`, CORS limitado a los orígenes locales, y un middleware rechaza
con 403 cualquier `Host` que no sea `127.0.0.1`/`localhost` (anti DNS-rebinding). Nada sale de la
máquina: no hay servidor central ni llamadas a IA remota.

## Contexto de despliegue

`SOLICITUD-INFRA.md` es la solicitud formal de roles RBAC a Infraestructura (Reader +
Cost Management Reader en la suscripción, Monitoring Contributor solo en `rg-reportes-linktic`).
Bloqueo vigente descrito ahí: la cuenta de prueba es "tenant level" sin suscripción asignada.

`README.md` lista las fases del MVP (F0–F4); F0–F4 ya están commiteadas.
