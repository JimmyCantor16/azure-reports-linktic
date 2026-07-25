@echo off
REM Azure Reports LinkTic - doble clic para encender.
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Primera vez: instalando...
  powershell -NoProfile -ExecutionPolicy Bypass -File "Instalar (Windows).ps1"
) else (
  start "" http://127.0.0.1:8788
  ".venv\Scripts\python.exe" "backend\main.py"
)
