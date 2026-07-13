@echo off
chcp 65001 >nul
title ShangjuHotel
echo ========================================
echo   Shangju Hotel Management System
echo ========================================
echo.

cd /d C:\Users\35270\Documents\Codex\2026-07-13\ban\hotel

echo [1/2] Starting server...
start /B "" "C:\Users\35270\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe" "app.py"

timeout /t 4 /nobreak >nul

echo [2/2] Opening application...
start msedge --app=http://localhost:5000/ --window-size=1400,900

echo.
echo System is running!
echo Close the window to stop.
pause
