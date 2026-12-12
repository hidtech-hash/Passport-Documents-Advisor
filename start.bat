@echo off
title PSK Intake (keep this window open while working)
cd /d "%~dp0"
if not exist "venv\Scripts\python.exe" (
  echo Setup is not complete: the venv folder is missing. Run install.bat first.
  pause
  exit /b 1
)
"venv\Scripts\python.exe" app.py
if errorlevel 1 (
  echo.
  echo The app stopped with an error. Copy the message above and send it to get it fixed.
  pause
)
