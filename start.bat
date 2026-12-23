@echo off
cd /d "%~dp0"
start /min cmd /k python -m uvicorn server:app --env-file .env
timeout /t 5 /nobreak >nul
start pythonw app.py
