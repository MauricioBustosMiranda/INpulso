@echo off
cd /d "%~dp0"
curl.exe -fsS --max-time 3 http://localhost:8002/api/v1/health 2>nul | findstr /c:"core" >nul
if not errorlevel 1 (
    start "" "http://localhost:8002"
    exit /b 0
)
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File "%~dp0scripts\Iniciar-Core.ps1"
if errorlevel 1 pause
