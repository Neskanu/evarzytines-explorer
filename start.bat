@echo off
title Start E-Varzytynes Explorer
echo ===================================================
echo     Starting E-Varzytynes Modern Explorer & Map
echo ===================================================
echo.
start "E-Varzytynes Backend" cmd /c "%~dp0run_backend.bat"
timeout /t 3 /nobreak >nul
start "E-Varzytynes Frontend" cmd /c "%~dp0run_frontend.bat"
timeout /t 3 /nobreak >nul
start http://localhost:5173
echo App launched in browser!
