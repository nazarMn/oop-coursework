@echo off
chcp 65001 >nul
title Racetrack — Гонки на папері
cd /d "%~dp0coursework\python"
python main.py
if errorlevel 1 (
    echo.
    echo Помилка запуску.
    pause
)
