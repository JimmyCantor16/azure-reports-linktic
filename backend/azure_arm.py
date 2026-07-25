"""Conector a Azure Resource Manager (ARM) usando la sesión de `az` ya logueada.

Filosofía Ripor: se pide UN token con `az account get-access-token` y se llama al
REST de ARM por HTTP directo (urllib) — seguro en paralelo, sin clonar nada, sin
que ninguna credencial salga de la máquina. Si el usuario no tiene suscripción,
se cae con gracia a datos de EJEMPLO (el producto es demostrable igual).
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

# En Windows `az` es `az.cmd`; shutil.which respeta PATHEXT y resuelve la ruta.
AZ = shutil.which("az") or "az"
ARM = "https://management.azure.com"

# === Carpeta de secretos INDEPENDIENTE de los fuentes del sistema ===
# Vive en el perfil del usuario (LOCALAPPDATA / ~/.config), NUNCA dentro del
# código del proyecto: así la clave jamás se sube al repo ni se comparte.
def _dir_secretos() -> Path:
    if os.name == "nt":
        base = Path(os.environ.get("LOCALAPPDATA", Path.home()))
        d = base / "AzureReportsLinkTic" / "secretos"
    else:
        d = Path.home() / ".config" / "azure-reports-linktic" / "secretos"
    d.mkdir(parents=True, exist_ok=True)
    leeme = d / "LEEME.txt"
    if not leeme.exists():
        leeme.write_text(
            "Deja aquí tu clave de Azure (credencial de SOLO LECTURA) en un archivo\n"
            "llamado azure.txt, una por línea:\n\n"
            "AZURE_TENANT_ID=...\nAZURE_CLIENT_ID=...\nAZURE_CLIENT_SECRET=...\n"
            "AZURE_SUBSCRIPTION_ID=...\n\n"
            "NUNCA la escribas en el chat. Esta carpeta está fuera del código del\n"
            "sistema y no se comparte con nadie.\n", encoding="utf-8")
    return d


_NOMBRE = re.compile(r"^[A-Z][A-Z0-9_]*$")


def leer_credenciales() -> dict:
    """Lee azure.txt de la carpeta de secretos -> {AZURE_*: valor}. Vacío si no hay."""
    d = _dir_secretos()
    creds: dict[str, str] = {}
    for archivo in d.glob("*.txt"):
        if archivo.name.lower() == "leeme.txt":
            continue
        for linea in archivo.read_text(encoding="utf-8", errors="ignore").splitlines():
            linea = linea.strip()
            if not linea or linea.startswith("#") or "=" not in linea:
                continue
            nombre, _, valor = linea.partition("=")
            nombre, valor = nombre.strip(), valor.strip()
            if _NOMBRE.match(nombre) and valor:
                creds[nombre] = valor
    return creds


def secretos_info() -> dict:
    """Ruta de la carpeta + NOMBRES de las claves presentes (nunca los valores)."""
    d = _dir_secretos()
    creds = leer_credenciales()
    return {"carpeta": str(d), "nombres": sorted(creds.keys()),
            "completa": all(k in creds for k in
                            ("AZURE_TENANT_ID", "AZURE_CLIENT_ID", "AZURE_CLIENT_SECRET", "AZURE_SUBSCRIPTION_ID"))}


_token = {"val": None, "exp": 0.0}
_token_sp = {"val": None, "exp": 0.0}
_lock = threading.Lock()


def _obtener_token_sp(creds: dict) -> str:
    """Token ARM por client-credentials (service principal), sin `az`."""
    now = time.time()
    if _token_sp["val"] and now < _token_sp["exp"]:
        return _token_sp["val"]
    with _lock:
        if _token_sp["val"] and time.time() < _token_sp["exp"]:
            return _token_sp["val"]
        url = f"https://login.microsoftonline.com/{creds['AZURE_TENANT_ID']}/oauth2/v2.0/token"
        body = urllib.parse.urlencode({
            "grant_type": "client_credentials",
            "client_id": creds["AZURE_CLIENT_ID"],
            "client_secret": creds["AZURE_CLIENT_SECRET"],
            "scope": ARM + "/.default",
        }).encode()
        req = urllib.request.Request(url, data=body, headers={
            "Content-Type": "application/x-www-form-urlencoded"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8", "replace"))
        _token_sp["val"] = data["access_token"]
        _token_sp["exp"] = now + int(data.get("expires_in", 3000)) - 120
        return _token_sp["val"]


def _get_token() -> str:
    # Prioridad: la CLAVE de la carpeta de secretos (service principal); si no
    # hay, la sesión interactiva de `az login`.
    creds = leer_credenciales()
    if creds.get("AZURE_CLIENT_SECRET") and creds.get("AZURE_TENANT_ID"):
        return _obtener_token_sp(creds)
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
    """¿Hay conexión a Azure y una suscripción usable? Nunca lanza.
    Primero la CLAVE de la carpeta de secretos (service principal); si no, `az`."""
    info = secretos_info()
    if info["completa"]:
        creds = leer_credenciales()
        try:
            _obtener_token_sp(creds)  # valida la clave pidiendo un token
            return {"logueado": True, "suscripcion": creds["AZURE_SUBSCRIPTION_ID"],
                    "nombre": "Conectado con tu clave (solo lectura)",
                    "usuario": creds.get("AZURE_CLIENT_ID"), "via": "clave"}
        except Exception as exc:
            return {"logueado": False, "suscripcion": None, "nombre": None,
                    "error": "La clave no fue aceptada por Azure: " + str(exc)[:150]}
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


def interpretar(peticion: str) -> dict:
    """Traduce lo que el gerente escribe en el chat a un 'foco' de reporte.
    Determinista (siempre responde) — el cerebro IA local puede refinarlo luego."""
    t = (peticion or "").lower()
    if any(w in t for w in ("costo", "gasto", "precio", "factura", "presupuesto", "cobr")):
        return {"foco": "costos", "titulo": "Costos de Azure",
                "desc": "Cuánto están costando tus proyectos de Azure."}
    if any(w in t for w in ("estado", "salud", "alerta", "riesgo", "incidente", "caíd", "critico", "crítico")):
        return {"foco": "estado", "titulo": "Estado y alertas",
                "desc": "Salud de tus recursos y dónde hay que poner atención."}
    if any(w in t for w in ("grupo", "proyecto", "equipo", "área", "area")):
        return {"foco": "grupos", "titulo": "Por proyecto",
                "desc": "Tus recursos y costos organizados por proyecto/grupo."}
    if any(w in t for w in ("recurso", "servicio", "máquina", "maquina", "vm", "infra", "inventario")):
        return {"foco": "recursos", "titulo": "Recursos de Azure",
                "desc": "Inventario de tus recursos de Azure y su tipo."}
    return {"foco": "resumen", "titulo": "Resumen de Azure",
            "desc": "Estado y costos de tus proyectos de Azure, de un vistazo."}


def _aplicar_foco(rep: dict, vista: dict, real: bool) -> dict:
    """Ajusta el reporte según lo que pidió el gerente (título + énfasis)."""
    rep["titulo"] = vista["titulo"]
    sufijo = "" if real else " (datos de ejemplo — conecta tu suscripción para los reales)"
    rep["descripcion"] = vista["desc"] + sufijo
    foco = vista["foco"]
    # Reordena los KPIs para poner primero lo que el gerente pidió.
    orden = {"costos": 2, "recursos": 0, "estado": 3, "grupos": 1}.get(foco)
    if orden is not None and orden < len(rep.get("kpis", [])):
        k = rep["kpis"].pop(orden); rep["kpis"].insert(0, k)
    return rep


def _workbook_serialized(rep: dict) -> str:
    """Arma el contenido de un Azure Workbook (markdown con KPIs + tabla)."""
    md = f"# {rep.get('titulo','Reporte de Azure')}\n\n{rep.get('descripcion','')}\n\n## Indicadores\n"
    for k in rep.get("kpis", []):
        md += f"- **{k.get('etiqueta')}:** {k.get('valor')}  ({k.get('delta','')})\n"
    t = rep.get("tabla") or {}
    cols = t.get("columnas") or []
    if cols:
        md += f"\n## {t.get('titulo','Detalle')}\n\n| " + " | ".join(cols) + " |\n"
        md += "|" + "|".join(["---"] * len(cols)) + "|\n"
        for fila in t.get("filas", []):
            cel = [(c.get("texto") if isinstance(c, dict) else str(c)) for c in fila]
            md += "| " + " | ".join(cel) + " |\n"
    md += "\n_Generado por Azure Reports LinkTic._\n"
    return json.dumps({"version": "Notebook/1.0", "items": [{"type": 1, "content": {"json": md}}]})


def desplegar_workbook(sub: str, rep: dict, rg: str = "rg-reportes-linktic",
                       location: str = "eastus") -> str:
    """Despliega el reporte como Azure Workbook nativo. Requiere Contributor
    sobre el resource group (existente). Devuelve el link del portal."""
    wid = str(uuid.uuid4())
    url = (f"{ARM}/subscriptions/{sub}/resourceGroups/{rg}"
           f"/providers/microsoft.insights/workbooks/{wid}?api-version=2022-04-01")
    body = {"location": location, "kind": "shared", "properties": {
        "displayName": rep.get("titulo", "Reporte de Azure"),
        "serializedData": _workbook_serialized(rep),
        "version": "Notebook/1.0", "category": "workbook",
        "sourceId": f"/subscriptions/{sub}"}}
    _rest("PUT", url, body, timeout=60)
    return (f"https://portal.azure.com/#@/resource/subscriptions/{sub}"
            f"/resourceGroups/{rg}/providers/microsoft.insights/workbooks/{wid}/workbook")


def construir_reporte(peticion: str = "") -> dict:
    """Reporte para el preview: datos REALES si hay suscripción; si no, ejemplo.
    `peticion` = lo que el gerente escribió en el chat (ajusta el foco)."""
    vista = interpretar(peticion)
    est = az_status()
    sub = est.get("suscripcion")
    if not sub:
        rep = _aplicar_foco(_reporte_ejemplo(), vista, real=False)
        return {"_fuente": "ejemplo", "_foco": vista["foco"], **rep}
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
        rep = _aplicar_foco(rep, vista, real=True)
        return {"_fuente": "azure", "_suscripcion": est.get("nombre"), "_foco": vista["foco"], **rep}
    except Exception as exc:
        rep = _aplicar_foco(_reporte_ejemplo(), vista, real=False)
        return {"_fuente": "ejemplo", "_error": str(exc)[:200], "_foco": vista["foco"], **rep}
