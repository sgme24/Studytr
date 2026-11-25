@echo off
chcp 65001 >nul
cd /d "%~dp0"
start "" pythonw "calendar_widget.py"
if errorlevel 1 (
    python "calendar_widget.py"
)
