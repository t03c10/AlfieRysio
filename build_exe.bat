@echo off
REM Builds dist\DesktopCats.exe (single file, no console, no Python needed to run it)
cd /d "%~dp0"
set "PY="
py -3 --version >nul 2>&1 && set "PY=py -3"
if not defined PY python --version >nul 2>&1 && set "PY=python"
if not defined PY (
  echo Python is not installed. Get it from https://www.python.org/downloads/
  echo and tick "Add python.exe to PATH", then run this file again.
  pause
  exit /b 1
)
%PY% -m pip install --upgrade pyinstaller PySide6 || goto :fail
%PY% -m PyInstaller --noconsole --onefile --clean --name DesktopCats --add-data "sprites;sprites" main.py || goto :fail
echo.
echo Done:  %~dp0dist\DesktopCats.exe
pause
exit /b 0
:fail
echo Build failed - see the messages above.
pause
exit /b 1
