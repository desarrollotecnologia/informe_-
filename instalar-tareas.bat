@echo off
cd /d "%~dp0"
echo Deja dos tareas de Windows para este usuario:
echo   6:00 todos los dias, y al encender el equipo si ese dia no se envio.
echo Ejecutelo una vez en el servidor, con el usuario que queda iniciado.
echo.
schtasks /Create /F /SC DAILY /ST 06:00 /TN "Colbeef Vitrina 06:00" /TR "cmd /c \"\"%~dp0diario.bat\"\""
if errorlevel 1 echo No se pudo crear la tarea de las 6:00.
schtasks /Create /F /SC ONSTART /DELAY 0002:00 /TN "Colbeef Vitrina al iniciar" /TR "cmd /c \"\"%~dp0al-iniciar.bat\"\""
if errorlevel 1 (
  echo La tarea al encender no quedo. Se registra al iniciar sesion.
  schtasks /Create /F /SC ONLOGON /DELAY 0002:00 /TN "Colbeef Vitrina al iniciar sesion" /TR "cmd /c \"\"%~dp0al-iniciar.bat\"\""
)
echo.
echo Listo. Revise el Programador de tareas: Colbeef Vitrina 06:00 y Colbeef Vitrina al iniciar.
pause
