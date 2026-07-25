"""Azure Reports LinkTic — servidor LOCAL (esqueleto Ripor).

Corre solo en 127.0.0.1. Sirve un chat + un preview (la base dorada) y arma el
reporte de Azure con tu sesión de `az` (datos reales) o con datos de ejemplo.
Ningún secreto sale de tu máquina.
"""
from __future__ import annotations

import json
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

import azure_arm

RAIZ = Path(__file__).resolve().parent.parent
FRONT = RAIZ / "frontend"
PREVIEW = RAIZ / "preview"

app = FastAPI(title="Azure Reports LinkTic")
# Solo orígenes locales (defensa básica).
app.add_middleware(CORSMiddleware, allow_origins=["http://127.0.0.1:8788", "http://localhost:8788"],
                   allow_methods=["*"], allow_headers=["*"])


@app.middleware("http")
async def solo_local(request: Request, call_next):
    """Filosofía Ripor: bloquear cualquier Host que no sea local (anti DNS-rebind)."""
    host = (request.headers.get("host") or "").split(":")[0]
    if host not in ("127.0.0.1", "localhost", ""):
        return JSONResponse({"error": "solo acceso local"}, status_code=403)
    resp = await call_next(request)
    # El preview cambia sus datos en cada reporte: sin caché para que se refresque.
    if request.url.path.startswith("/preview"):
        resp.headers["Cache-Control"] = "no-store"
    return resp


@app.get("/")
def raiz():
    return FileResponse(FRONT / "index.html")


@app.get("/api/status")
def status():
    est = azure_arm.az_status()
    return {"ok": True, "azure": est,
            "modo": "real" if est.get("suscripcion") else "ejemplo"}


@app.post("/api/report")
def report():
    """Arma el reporte (real o ejemplo) y lo inyecta en el preview."""
    rep = azure_arm.construir_reporte()
    # Escribe los datos en el preview para que el iframe los muestre.
    datos = {k: v for k, v in rep.items() if not k.startswith("_")}
    (PREVIEW / "datos.js").write_text(
        "window.DATOS = " + json.dumps(datos, ensure_ascii=False, indent=2) + ";\n",
        encoding="utf-8")
    return {"ok": True, "fuente": rep.get("_fuente"),
            "suscripcion": rep.get("_suscripcion"), "error": rep.get("_error"),
            "titulo": datos.get("titulo")}


@app.post("/api/publicar")
def publicar():
    """F3: desplegará el Azure Workbook. Por ahora, honesto: pendiente."""
    est = azure_arm.az_status()
    if not est.get("suscripcion"):
        return {"ok": False, "mensaje": "Necesitas una suscripción de Azure (az login con acceso) para publicar."}
    return {"ok": False, "mensaje": "Publicar en Azure llega en la Fase 3 (Workbook nativo). El preview y compartir ya funcionan."}


# El preview (base dorada) se sirve como estático; lee su propio datos.js.
app.mount("/preview", StaticFiles(directory=str(PREVIEW), html=True), name="preview")
app.mount("/frontend", StaticFiles(directory=str(FRONT), html=True), name="frontend")


if __name__ == "__main__":
    import uvicorn
    print("Azure Reports LinkTic -> http://127.0.0.1:8788")
    uvicorn.run(app, host="127.0.0.1", port=8788, log_level="warning")
