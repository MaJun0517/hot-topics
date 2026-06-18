#!/usr/bin/env bash
# 每日热点平台 — 一键启动 (Git Bash / macOS / Linux)
set -e

DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$DIR"

echo ""
echo "  🔥 每日热点平台 — 一键启动"
echo "  ================================"
echo ""

# 检查虚拟环境
if [ ! -f ".venv/Scripts/python.exe" ] && [ ! -f ".venv/bin/python" ]; then
    echo "  [错误] 未找到 .venv，请先运行: python -m venv .venv"
    exit 1
fi

# 激活虚拟环境
if [ -f ".venv/Scripts/activate" ]; then
    source .venv/Scripts/activate
else
    source .venv/bin/activate
fi

# 安装前端依赖（首次）
if [ ! -d "frontend/node_modules" ]; then
    echo "  [信息] 正在安装前端依赖..."
    cd frontend && npm install && cd ..
fi

# 创建日志目录
mkdir -p logs

echo "  [1/2] 启动后端 Django (端口 8000)..."
python manage.py runserver 0.0.0.0:8000 &
BACKEND_PID=$!

echo "  [2/2] 启动前端 Vue (端口 5173)..."
cd frontend && npm run dev -- --host 0.0.0.0 &
FRONTEND_PID=$!
cd ..

echo ""
echo "  ================================"
echo "  ✅ 启动完成!"
echo ""
echo "     前端页面:  http://localhost:5173"
echo "     API 接口:  http://localhost:8000/api"
echo "     后台管理:  http://localhost:8000/admin"
echo "  ================================"
echo ""
echo "  按 Ctrl+C 停止所有服务"
echo ""

# 捕获退出信号，清理子进程
cleanup() {
    echo ""
    echo "  正在停止服务..."
    kill $BACKEND_PID 2>/dev/null
    kill $FRONTEND_PID 2>/dev/null
    echo "  已停止。"
    exit 0
}
trap cleanup SIGINT SIGTERM

# 等待子进程
wait
