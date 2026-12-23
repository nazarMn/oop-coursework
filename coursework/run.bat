@echo off
chcp 65001 >nul
cd /d "%~dp0python"
python main.py
if errorlevel 1 pause
