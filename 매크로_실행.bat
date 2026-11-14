@echo off
chcp 65001 >nul
cd /d "%~dp0"
start "" pythonw "roblox_afk_macro.py"
if errorlevel 1 (
    python "roblox_afk_macro.py"
)
