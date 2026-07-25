# Azure Reports LinkTic

App **local** que, por **chat**, genera **reportería de Azure** para gerentes: junta
tus datos reales de Azure, muestra un **preview local hermoso** y (próximamente)
**publica el tablero en Azure** — con pocos clics y **sin que ningún secreto salga
de tu máquina**.

Construido bajo la filosofía **Ripor** (local-first, tus propias sesiones, cero
secretos en servidor) y reutilizando la **base dorada de dashboard** del Meta-Agente.

## Encender (Windows)
1. Requisito: **Python 3** (marca "Add to PATH" al instalar) y, para datos reales,
   **Azure CLI** (`winget install Microsoft.AzureCLI`) con `az login`.
2. Clic derecho en **`Instalar (Windows).ps1`** → "Ejecutar con PowerShell".
3. Se abre `http://127.0.0.1:8788`. Escribe qué reporte quieres → se arma a la derecha.

Sin `az login` funciona igual con **datos de ejemplo** (para demostrar). Con `az login`
y acceso a una suscripción, usa **tus datos reales**.

## Especificación del MVP (SPARC)
- **Fuentes:** Azure (recursos + costos) vía Resource Graph + Cost Management. Fallback a ejemplo.
- **Salida:** preview local + compartir (link/PDF) + publicar Workbook en Azure (Fase 3).
- **Seguridad:** solo `127.0.0.1`, valida Host; usa tu `az login`; nada viaja a un servidor ni a la IA.

## Fases
- **F0 Scaffold** ✅ — app local + chat + preview (base dorada) + estado az.
- **F1 Datos reales** — Resource Graph + Cost (código listo en `azure_arm.py`; se activa con suscripción).
- **F2 Chat → reporte** — la IA local traduce la petición del chat a queries + layout.
- **F3 Publicar Workbook** en Azure nativo.
- **F4 Pulido** — instalador siempre-on, compartir PDF, guía del profesor.

## Piezas
| Archivo | Rol |
|---|---|
| `backend/main.py` | Servidor FastAPI local (127.0.0.1) + chat + preview. |
| `backend/azure_arm.py` | Token ARM (`az`) + Resource Graph + Cost, con fallback a ejemplo. |
| `frontend/index.html` | Chat + preview en vivo (un solo archivo). |
| `preview/` | La base dorada (motor del tablero, lee `datos.js`). |
