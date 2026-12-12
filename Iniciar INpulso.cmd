@echo off
setlocal
cd /d "%~dp0"
curl.exe -fsS --max-time 2 http://localhost:8000/health 2>nul | findstr /c:"local_demo" >nul
if not errorlevel 1 (
    start "" "http://localhost:8000"
    exit /b 0
)
if not exist ".venv\Scripts\python.exe" (
    py -m venv .venv || goto fallo
)
".venv\Scripts\python.exe" -c "import fastapi,uvicorn,tzdata" 2>nul || (
    ".venv\Scripts\python.exe" -m pip install -r backend\requirements.txt || goto fallo
)
if not exist "frontend\dist\index.html" (
    pushd frontend
    call npm.cmd ci || goto fallo
    call npm.cmd run build:web || goto fallo
    popd
)
cd backend
echo INpulso: http://localhost:8000
"..\.venv\Scripts\python.exe" -m uvicorn main:app --host 0.0.0.0 --port 8000 || goto fallo
exit /b 0
:fallo
pause
exit /b 1
