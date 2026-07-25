# Azure Reports LinkTic — instalar y encender (Windows).
# Doble clic derecho -> "Ejecutar con PowerShell", o desde una terminal:  .\Instalar (Windows).ps1
$ErrorActionPreference = "Stop"
$raiz = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $raiz

$py = (Get-Command python -ErrorAction SilentlyContinue).Source
if (-not $py) { Write-Host "Instala Python 3 (marca 'Add to PATH')." ; exit 1 }

if (-not (Test-Path ".venv")) { & $py -m venv .venv }
& ".\.venv\Scripts\python.exe" -m pip install --quiet --upgrade pip
& ".\.venv\Scripts\python.exe" -m pip install --quiet -r requirements.txt

Write-Host "Encendiendo Azure Reports LinkTic en http://127.0.0.1:8788 ..."
Start-Process "http://127.0.0.1:8788"
& ".\.venv\Scripts\python.exe" "backend\main.py"
