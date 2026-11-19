@echo off
title E-Varzytynes Frontend (Vite)
echo Starting E-Varzytynes Frontend UI on http://localhost:5173 ...
cd /d "%~dp0\frontend"
for /f "delims=" %%i in ('powershell -Command "(Get-ChildItem -Path \"$env:LOCALAPPDATA\Microsoft\WinGet\Packages\" -Filter \"node.exe\" -Recurse | Select-Object -First 1).FullName"') do set NODE_EXE=%%i
for %%F in ("%NODE_EXE%") do set NODE_DIR=%%~dpF
set PATH=%NODE_DIR%;%PATH%
cmd.exe /c "npm run dev"
pause
