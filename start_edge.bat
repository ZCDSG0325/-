@echo off

chcp 65001 >nul

title 尚居酒店管理系统

echo ========================================

echo     尚居酒店管理系统 - 正在启动...

echo ========================================

echo.

set PYTHON_PATH=C:\Users\35270\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe

set APP_DIR=C:\Users\35270\Documents\Codex\2026-07-13\ban\hotel

echo [1/2] 启动后端服务...

start "" /B "%PYTHON_PATH%" "%APP_DIR%\app.py"

timeout /t 3 /nobreak >nul

echo [2/2] 正在打开桌面应用模式...

start msedge --app=http://localhost:5000/ --window-size=1400,900

echo.

echo 系统已启动！应用模式窗口已打开（无地址栏）

echo 关闭应用窗口后，可在此按任意键关闭后台服务

pause >nul