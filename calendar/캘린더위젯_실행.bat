@echo off
chcp 65001 >nul
cd /d "%~dp0"
where pythonw >nul 2>&1
if %errorlevel%==0 (
    start "" pythonw "calendar_widget.py"
    exit /b 0
)
where pyw >nul 2>&1
if %errorlevel%==0 (
    start "" pyw "calendar_widget.py"
    exit /b 0
)
python "calendar_widget.py"
if errorlevel 1 pause
