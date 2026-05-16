@echo off
setlocal
cd /d "%~dp0"
set "BACKDIR=%~dp0frontend\backend"

echo ========================================================================
echo   AI Structural Estimation — starting backend + frontend
echo ========================================================================
echo.
echo [1/2] Opening BACKEND in a new window ^(port 8000^)...
echo       Keep that window OPEN while using the app.
start "AI Estimation - BACKEND" /D "%BACKDIR%" cmd /k "echo Backend: http://127.0.0.1:8000 ^& python -m uvicorn main:app --host 127.0.0.1 --port 8000"
echo       Waiting 8 seconds for server to bind...
timeout /t 8 /nobreak >nul
echo.
echo [2/2] Starting Streamlit in this window...
echo.
python -m streamlit run frontend/app.py
pause
endlocal
