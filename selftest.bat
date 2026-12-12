@echo off
cd /d %~dp0
call venv\Scripts\activate
python tests\test_rules.py
python tests\test_app.py
pause
