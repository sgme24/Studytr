@echo off
chcp 65001 >nul
cd /d "%~dp0"
start "" pythonw "study_tracker.py"
if errorlevel 1 (
    python "study_tracker.py"
)
