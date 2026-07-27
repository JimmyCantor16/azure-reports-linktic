"""Azure Reports LinkTic — servidor LOCAL (esqueleto Ripor).

Corre solo en 127.0.0.1. Sirve un chat + un preview (la base dorada) y arma el
reporte de Azure con tu sesión de `az` (datos reales) o con datos de ejemplo.
Ningún secreto sale de tu máquina.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

import azure_arm

RAIZ = Path(__file__).resolve().parent.parent
FRONT = RAIZ / "frontend"
PREVIEW = RAIZ / "preview"

# En un despliegue (Render pone la variable RENDER) SÍ se permite acceso remoto,
# porque en el servidor NO hay secretos ni sesión de `az`: corre en modo EJEMPLO.
# En tu máquina sigue siendo LOCAL-ONLY por defecto (filosofía Ripor).
PERMITIR_REMOTO = bool(os.environ.get("RENDER") or os.environ.get("PERMITIR_REMOTO"))

app = FastAPI(title="Azure Reports LinkTic")
# CORS: local por defecto; en despliegue, mismo-origen (no hace falta abrir).
app.add_middleware(CORSMiddleware, allow_origins=["http://127.0.0.1:8788", "http://localhost:8788"],
                   allow_methods=["*"], allow_headers=["*"])


@app.middleware("http")
async def solo_local(request: Request, call_next):
    """Filosofía Ripor: bloquear cualquier Host que no sea local (anti DNS-rebind).
    Se relaja SOLO en despliegue (RENDER), donde no hay secretos y corre en ejemplo."""
    host = (request.headers.get("host") or "").split(":")[0]
    if not PERMITIR_REMOTO and host not in ("127.0.0.1", "localhost", ""):
        return JSONResponse({"error": "solo acceso local"}, status_code=403)
    resp = await call_next(request)
    # El preview cambia sus datos en cada reporte: sin caché para que se refresque.
    if request.url.path.startswith("/preview"):
        resp.headers["Cache-Control"] = "no-store"
    return resp


@app.get("/")
def raiz():
    return FileResponse(FRONT / "index.html")


@app.get("/auditoria")
def auditoria():
    """Página de auditoría del despliegue a producción (visible en vivo)."""
    return FileResponse(FRONT / "auditoria.html")


@app.get("/api/status")
def status():
    est = azure_arm.az_status()
    return {"ok": True, "azure": est,
            "modo": "real" if est.get("suscripcion") else "ejemplo"}


@app.get("/api/azure/secretos")
def azure_secretos():
    """Ruta SEGURA (fuera de los fuentes) donde el usuario deja su clave de Azure."""
    info = azure_arm.secretos_info()
    return {"ok": True, **info,
            "instruccion": "Deja tu clave de Azure (SOLO LECTURA) en un archivo azure.txt "
                           "dentro de esta carpeta, una por línea (AZURE_TENANT_ID=..., "
                           "AZURE_CLIENT_ID=..., AZURE_CLIENT_SECRET=..., AZURE_SUBSCRIPTION_ID=...). "
                           "Nunca la escribas en el chat."}


def _datos_actuales() -> dict:
    """Lee el reporte que hay ahora mismo en el preview."""
    txt = (PREVIEW / "datos.js").read_text(encoding="utf-8")
    return json.loads(txt[txt.index("{"): txt.rindex("}") + 1])


def _html_autocontenido() -> str:
    """Un solo .html con TODO inline (CSS+JS+datos+logo): se comparte/abre en cualquier lado."""
    html = (PREVIEW / "index.html").read_text(encoding="utf-8")
    css = (PREVIEW / "estilos.css").read_text(encoding="utf-8")
    appjs = (PREVIEW / "app.js").read_text(encoding="utf-8")
    datosjs = (PREVIEW / "datos.js").read_text(encoding="utf-8")
    logo = (PREVIEW / "logo.svg").read_text(encoding="utf-8")
    import base64
    logo_uri = "data:image/svg+xml;base64," + base64.b64encode(logo.encode()).decode()
    html = html.replace('<link rel="stylesheet" href="estilos.css" />', f"<style>{css}</style>")
    html = html.replace('<script src="datos.js"></script>', f"<script>{datosjs}</script>")
    html = html.replace('<script src="app.js"></script>', f"<script>{appjs}</script>")
    html = html.replace('src="logo.svg"', f'src="{logo_uri}"')
    return html


@app.post("/api/report")
async def report(request: Request):
    """Arma el reporte según lo que pide el gerente (chat) y lo inyecta en el preview."""
    try:
        body = await request.json()
    except Exception:
        body = {}
    peticion = (body or {}).get("peticion", "")
    rep = azure_arm.construir_reporte(peticion)
    datos = {k: v for k, v in rep.items() if not k.startswith("_")}
    (PREVIEW / "datos.js").write_text(
        "window.DATOS = " + json.dumps(datos, ensure_ascii=False, indent=2) + ";\n",
        encoding="utf-8")
    return {"ok": True, "fuente": rep.get("_fuente"), "foco": rep.get("_foco"),
            "suscripcion": rep.get("_suscripcion"), "error": rep.get("_error"),
            "titulo": datos.get("titulo")}


@app.post("/api/compartir")
def compartir():
    """Genera un HTML autocontenido del reporte actual (compartible sin Azure)."""
    salida = RAIZ / "reportes"
    salida.mkdir(exist_ok=True)
    ruta = salida / "reporte-azure.html"
    ruta.write_text(_html_autocontenido(), encoding="utf-8")
    return {"ok": True, "url": "/reportes/reporte-azure.html", "archivo": str(ruta),
            "mensaje": "Reporte generado como archivo HTML (se abrió en otra pestaña). "
                       "Compártelo por correo, o para PDF usa Imprimir → Guardar como PDF."}


@app.post("/api/publicar")
def publicar():
    """Despliega el reporte como Azure Workbook nativo (si hay suscripción con escritura)."""
    est = azure_arm.az_status()
    sub = est.get("suscripcion")
    if not sub:
        return {"ok": False, "mensaje": "Necesitas conectar Azure (az login) con acceso a una "
                "suscripción para publicar el Workbook. Mientras tanto, usa «Compartir» (HTML/PDF)."}
    try:
        link = azure_arm.desplegar_workbook(sub, _datos_actuales())
        return {"ok": True, "link": link, "mensaje": "¡Publicado en Azure! Ábrelo aquí: " + link}
    except Exception as exc:
        return {"ok": False, "mensaje": "No pude publicar (¿tienes rol Contributor sobre el grupo "
                "'rg-reportes-linktic'?). Detalle: " + str(exc)[:200]}


# El preview (base dorada) se sirve como estático; lee su propio datos.js.
(RAIZ / "reportes").mkdir(exist_ok=True)
app.mount("/preview", StaticFiles(directory=str(PREVIEW), html=True), name="preview")
app.mount("/reportes", StaticFiles(directory=str(RAIZ / "reportes"), html=True), name="reportes")
app.mount("/frontend", StaticFiles(directory=str(FRONT), html=True), name="frontend")


if __name__ == "__main__":
    import uvicorn
    print("Azure Reports LinkTic -> http://127.0.0.1:8788")
    uvicorn.run(app, host="127.0.0.1", port=8788, log_level="warning")
