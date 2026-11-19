@echo off
title E-Varzytynes Backend (FastAPI)
echo Starting E-Varzytynes Backend API on http://127.0.0.1:8000 ...
cd /d "%~dp0\backend"
set PYTHONPATH=%~dp0\backend
"C:\Users\Admin\AppData\Local\Programs\Python\Python312\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
pause
