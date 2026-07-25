"""Conector a Azure Resource Manager (ARM) usando la sesión de `az` ya logueada.

Filosofía Ripor: se pide UN token con `az account get-access-token` y se llama al
REST de ARM por HTTP directo (urllib) — seguro en paralelo, sin clonar nada, sin
que ninguna credencial salga de la máquina. Si el usuario no tiene suscripción,
se cae con gracia a datos de EJEMPLO (el producto es demostrable igual).
"""
from __future__ import annotations

import json
import shutil
import subprocess
import threading
import time
import urllib.error
import urllib.request

# En Windows `az` es `az.cmd`; shutil.which respeta PATHEXT y resuelve la ruta.
AZ = shutil.which("az") or "az"
ARM = "https://management.azure.com"

_token = {"val": None, "exp": 0.0}
_lock = threading.Lock()


def _get_token() -> str:
    now = time.time()
    if _token["val"] and now < _token["exp"]:
        return _token["val"]
    with _lock:
        if _token["val"] and time.time() < _token["exp"]:
            return _token["val"]
        r = subprocess.run(
            [AZ, "account", "get-access-token", "--resource", ARM, "-o", "json"],
            capture_output=True, text=True, timeout=40,
        )
        if r.returncode != 0:
            raise RuntimeError((r.stderr or r.stdout or "az token error").strip()[:300])
        data = json.loads(r.stdout)
        _token["val"] = data["accessToken"]
        _token["exp"] = now + 2700
        return _token["val"]


def _rest(method: str, url: str, body: dict | None = None, timeout: int = 40) -> dict:
    token = _get_token()
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={
        "Authorization": "Bearer " + token,
        "Content-Type": "application/json",
        "Accept": "application/json",
    })
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8", "replace").strip()
    return json.loads(raw) if raw else {}


def az_status() -> dict:
    """¿Hay sesión de az y una suscripción usable? Nunca lanza."""
    try:
        r = subprocess.run([AZ, "account", "show", "-o", "json"],
                           capture_output=True, text=True, timeout=20)
        if r.returncode != 0:
            return {"logueado": False, "suscripcion": None, "nombre": None}
        acc = json.loads(r.stdout)
        nombre = acc.get("name") or ""
        # Cuenta "tenant level" = logueado pero SIN suscripción usable -> modo ejemplo.
        tenant_level = ("tenant level" in nombre.lower()) or (acc.get("id") == acc.get("tenantId"))
        sub = None if tenant_level else acc.get("id")
        return {"logueado": True, "suscripcion": sub, "nombre": nombre or None,
                "usuario": (acc.get("user") or {}).get("name")}
    except Exception:
        return {"logueado": False, "suscripcion": None, "nombre": None}


# --- Consultas reales (se activan cuando hay suscripción) ---
def resource_graph(sub: str, query: str) -> list[dict]:
    url = f"{ARM}/providers/Microsoft.ResourceGraph/resources?api-version=2021-03-01"
    out = _rest("POST", url, {"subscriptions": [sub], "query": query})
    return out.get("data", []) if isinstance(out.get("data"), list) else []


def costos_por_mes(sub: str) -> list[dict]:
    """Costo mensual de los últimos meses (Cost Management REST)."""
    url = (f"{ARM}/subscriptions/{sub}/providers/Microsoft.CostManagement/query"
           f"?api-version=2023-03-01")
    body = {
        "type": "ActualCost", "timeframe": "TheLastYear",
        "dataset": {"granularity": "Monthly",
                    "aggregation": {"total": {"name": "Cost", "function": "Sum"}}},
    }
    out = _rest("POST", url, body)
    filas = (out.get("properties") or {}).get("rows") or []
    # filas: [costo, fecha(YYYYMM int), moneda]
    res = []
    for f in filas[-6:]:
        try:
            ym = str(f[1]); et = ym[4:6] + "/" + ym[2:4]
            res.append({"etiqueta": et, "valor": round(float(f[0]))})
        except Exception:
            continue
    return res


# --- Datos de EJEMPLO (cuando no hay suscripción: demostrable igual) ---
def _reporte_ejemplo() -> dict:
    return {
        "nombre": "Azure Reports LinkTic", "titulo": "Resumen de Azure",
        "descripcion": "Estado y costos de tus proyectos de Azure (datos de ejemplo — conecta tu suscripción para ver los reales).",
        "tema": "vidrio", "secciones": ["Resumen", "Recursos", "Costos"],
        "kpis": [
            {"etiqueta": "Recursos totales", "valor": "42", "delta": "+3 este mes", "icono": "☁️"},
            {"etiqueta": "Grupos de recursos", "valor": "7", "delta": "sin cambios", "icono": "📁"},
            {"etiqueta": "Costo del mes", "valor": "$8,450", "delta": "+6%", "baja": True, "icono": "💳"},
            {"etiqueta": "Tipos de recurso", "valor": "13", "delta": "+1", "icono": "🧩"},
        ],
        "grafica_lineas": {"titulo": "Costo mensual", "datos": [
            {"etiqueta": "Ene", "valor": 7200}, {"etiqueta": "Feb", "valor": 7600},
            {"etiqueta": "Mar", "valor": 7400}, {"etiqueta": "Abr", "valor": 8100},
            {"etiqueta": "May", "valor": 8450}]},
        "grafica_barras": {"titulo": "Recursos por tipo", "datos": [
            {"etiqueta": "VM", "valor": 12}, {"etiqueta": "Storage", "valor": 9},
            {"etiqueta": "SQL", "valor": 6}, {"etiqueta": "Web", "valor": 8}]},
        "tabla": {"titulo": "Recursos", "columnas": ["Nombre", "Tipo", "Grupo", "Estado"], "filas": [
            ["core-vm-01", "Virtual Machine", "prod-rg", {"texto": "Operativo", "estado": "ok"}],
            ["sql-prod", "SQL Database", "prod-rg", {"texto": "Advertencia", "estado": "alerta"}],
            ["blobstore1", "Storage", "data-rg", {"texto": "Operativo", "estado": "ok"}],
            ["app-web", "App Service", "web-rg", {"texto": "Operativo", "estado": "ok"}]]},
    }


def construir_reporte() -> dict:
    """Reporte para el preview: datos REALES si hay suscripción; si no, ejemplo."""
    est = az_status()
    sub = est.get("suscripcion")
    if not sub:
        return {"_fuente": "ejemplo", **_reporte_ejemplo()}
    try:
        por_tipo = resource_graph(sub, "Resources | summarize c=count() by type | order by c desc | take 6")
        total = resource_graph(sub, "Resources | summarize c=count()")
        grupos = resource_graph(sub, "ResourceContainers | where type =~ 'microsoft.resources/subscriptions/resourcegroups' | summarize c=count()")
        recientes = resource_graph(sub, "Resources | project name, type, resourceGroup | take 8")
        costos = costos_por_mes(sub)
        n_total = (total[0].get("c") if total else 0) or 0
        n_grupos = (grupos[0].get("c") if grupos else 0) or 0
        rep = _reporte_ejemplo()
        rep["descripcion"] = f"Estado y costos reales de la suscripción «{est.get('nombre')}»."
        rep["kpis"][0]["valor"] = str(n_total)
        rep["kpis"][1]["valor"] = str(n_grupos)
        rep["kpis"][3]["valor"] = str(len(por_tipo))
        if costos:
            rep["grafica_lineas"]["datos"] = costos
            rep["kpis"][2]["valor"] = "$" + format(costos[-1]["valor"], ",")
        if por_tipo:
            rep["grafica_barras"]["datos"] = [
                {"etiqueta": (t.get("type", "?").split("/")[-1] or "?")[:12], "valor": t.get("c", 0)}
                for t in por_tipo]
        if recientes:
            rep["tabla"]["columnas"] = ["Nombre", "Tipo", "Grupo"]
            rep["tabla"]["filas"] = [
                [r.get("name", ""), (r.get("type", "").split("/")[-1] or ""), r.get("resourceGroup", "")]
                for r in recientes]
        return {"_fuente": "azure", "_suscripcion": est.get("nombre"), **rep}
    except Exception as exc:
        rep = _reporte_ejemplo()
        return {"_fuente": "ejemplo", "_error": str(exc)[:200], **rep}
