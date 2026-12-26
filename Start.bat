@echo off
cd /d "%~dp0"
where pyw >nul 2>nul
if errorlevel 1 (
  echo Python 3.10 or later is required: https://www.python.org/downloads/
  pause
  exit /b 1
)
start "" pyw -3 app.pyw
