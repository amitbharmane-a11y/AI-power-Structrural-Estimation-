@echo off
cd /d "%~dp0frontend\backend"
echo Starting backend on http://127.0.0.1:8000 ...
echo Keep this window open while using the app.
python -m uvicorn main:app --host 127.0.0.1 --port 8000
if errorlevel 1 (
    echo.
    echo If that failed, ensure Python is installed and dependencies are installed:
    echo   pip install uvicorn fastapi
)
pause
