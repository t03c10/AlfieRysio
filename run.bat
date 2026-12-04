@echo off
cd /d "%~dp0"
set "RUN="
where pyw >nul 2>&1 && (set "RUN=pyw" & set "PIP=py")
if not defined RUN where pythonw >nul 2>&1 && (set "RUN=pythonw" & set "PIP=python")
if not defined RUN (
  echo Python was not found on this PC.
  echo Install it from https://www.python.org/downloads/ and tick
  echo "Add python.exe to PATH" in the installer, then run this file again.
  pause
  exit /b 1
)
%PIP% -m pip install -q PySide6
start "" %RUN% main.py
