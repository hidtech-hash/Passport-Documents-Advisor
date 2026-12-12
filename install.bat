@echo off
cd /d %~dp0
echo Setting up PSK Intake (needs Python 3.11+ on PATH, internet for this step only)...
python -m venv venv || goto :err
call venv\Scripts\activate
pip install -r requirements.txt || goto :err
playwright install chromium || goto :err
powershell -ExecutionPolicy Bypass -File "%~dp0make_shortcut.ps1"
if not exist .env copy .env.example .env >nul
echo.
echo Done. Use the "PSK Intake" shortcut on your Desktop.
pause
exit /b 0
:err
echo Setup failed: read the message above.
pause
exit /b 1
