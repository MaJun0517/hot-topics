# Dockerfile — 多阶段构建
# ==========================
# 阶段 1: 构建前端
FROM node:22-alpine AS frontend-builder
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# 阶段 2: Django 应用
FROM python:3.13-slim
WORKDIR /app

# 系统依赖
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Python 依赖
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt gunicorn

# 应用代码
COPY manage.py .
COPY myapp/ myapp/
COPY myproject/ myproject/

# 前端静态文件
COPY --from=frontend-builder /app/frontend/dist /app/frontend/dist

# 目录
RUN mkdir -p /app/logs /app/staticfiles

# 收集静态文件
RUN python manage.py collectstatic --noinput

EXPOSE 8000

# 健康检查
HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
    CMD curl -f http://localhost:8000/api/platforms/ || exit 1

CMD ["gunicorn", "myproject.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "3", "--access-logfile", "-"]
