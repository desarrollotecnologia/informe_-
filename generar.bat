@echo off
cd /d "%~dp0"
python -m app.main
if errorlevel 1 exit /b 1
start "" "%~dp0salida\portafolio comercial - vitrina colbeef.pdf"
