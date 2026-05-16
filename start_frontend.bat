@echo off
cd /d "%~dp0"
echo Starting Streamlit frontend...
python -m streamlit run frontend/app.py
pause
