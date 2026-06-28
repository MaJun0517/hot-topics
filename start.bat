@echo off
chcp 65001 >nul
title 每日热点平台

echo.
echo   🔥 每日热点平台 — 一键启动
echo   ================================
echo.

cd /d "%~dp0"

:: 检查虚拟环境
if not exist ".venv\Scripts\python.exe" (
    echo   [错误] 未找到 .venv 虚拟环境，请先运行: python -m venv .venv
    pause
    exit /b 1
)

:: 检查 Python 依赖
.venv\Scripts\python.exe -c "import django" 2>nul
if errorlevel 1 (
    echo   [信息] 正在安装 Python 依赖...
    .venv\Scripts\pip.exe install -r requirements.txt
)

:: 运行数据库迁移
echo   [信息] 检查数据库迁移...
.venv\Scripts\python.exe manage.py migrate --noinput

:: 检查前端依赖
if not exist "frontend\node_modules" (
    echo   [信息] 正在安装前端依赖...
    cd frontend
    call npm install
    cd ..
)

:: 创建日志目录
if not exist "logs" mkdir logs

echo   [1/2] 启动后端 Django (端口 8000)...
cd /d "%~dp0"
start "Django API" .venv\Scripts\python.exe manage.py runserver 0.0.0.0:8000

echo   [2/2] 启动前端 Vue (端口 5173)...
cd /d "%~dp0frontend"
start "Vue Frontend" npm run dev -- --host 0.0.0.0 --port 5173

echo.
echo   ================================
echo   ✅ 启动完成! 浏览器访问:
echo.
echo       http://localhost:5173
echo.
echo   后端 API:  http://localhost:8000/api
echo   后台管理:  http://localhost:8000/admin
echo   ================================
echo.

timeout /t 5 >nul
start http://localhost:5173
