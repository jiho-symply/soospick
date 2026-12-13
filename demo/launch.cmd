@echo off
setlocal
cd /d "%~dp0.."
set DEMO_OPEN=1
.venv\Scripts\python.exe -m demo.app
if errorlevel 1 pause
