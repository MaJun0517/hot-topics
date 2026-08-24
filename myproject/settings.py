"""
Django settings for Hot Topics Platform.

环境变量管理：所有敏感配置通过 .env 文件注入。
"""
import os
import environ
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

# ---- 环境变量 ----
env = environ.Env(
    DEBUG=(bool, False),
    ALLOWED_HOSTS=(list, ['localhost', '127.0.0.1']),
    DATABASE_URL=(str, f'sqlite:///{BASE_DIR / "db.sqlite3"}'),
    SECRET_KEY=(str, 'django-insecure-dev-only-change-me'),
    CORS_ORIGINS=(list, ['http://localhost:5175', 'http://127.0.0.1:5175']),
    LOG_LEVEL=(str, 'INFO'),
    # 飞书推送目标用户
    FEISHU_USER_ID=(str, ''),
    # AnySearch CLI 路径（兜底抓取工具，默认 ~/.claude/skills/anysearch/...）
    ANYSEARCH_CLI=(str, str(Path.home() / '.claude' / 'skills' / 'anysearch' / 'scripts' / 'anysearch_cli.py')),
    # Crawl4AI 自托管渲染服务（空 = 退化为直连 HTML）
    CRAWL4AI_URL=(str, ''),
    CRAWL4AI_TOKEN=(str, ''),
    # Firecrawl 云抓取（兜底）
    FIRECRAWL_API_KEY=(str, ''),
    FIRECRAWL_API_URL=(str, 'https://api.firecrawl.dev'),
    # Agent-Reach CLI（多平台读取/搜索，安装后填可执行路径）
    AGENT_REACH_CLI=(str, ''),
    # 采集限速（每后端最小间隔秒 + 最大并发源数）
    COLLECT_MIN_INTERVAL_SECONDS=(float, 2.0),
    COLLECT_MAX_WORKERS=(int, 8),
    # AI 服务
    AI_LLM_ENABLED=(bool, False),
    AI_LLM_API_URL=(str, 'https://api.openai.com/v1/chat/completions'),
    AI_LLM_API_KEY=(str, ''),
    AI_LLM_MODEL=(str, 'gpt-4o-mini'),
)

environ.Env.read_env(BASE_DIR / '.env')

# ---- 核心安全 ----
SECRET_KEY = env('SECRET_KEY')
DEBUG = env('DEBUG')
ALLOWED_HOSTS = env('ALLOWED_HOSTS')

# ---- 应用定义 ----
INSTALLED_APPS = [
    'simpleui',
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'rest_framework',
    'rest_framework.authtoken',
    'corsheaders',
    'myapp',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'corsheaders.middleware.CorsMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'myproject.urls'
WSGI_APPLICATION = 'myproject.wsgi.application'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

# ---- 数据库 ----
DATABASES = {'default': env.db()}

# ---- 密码验证 ----
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

# ---- 国际化 ----
LANGUAGE_CODE = 'zh-hans'
TIME_ZONE = 'Asia/Shanghai'
USE_I18N = True
USE_TZ = True

# ---- 静态文件 ----
STATIC_URL = 'static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'

# ---- CORS ----
CORS_ALLOWED_ORIGINS = env('CORS_ORIGINS')

# ---- DRF ----
REST_FRAMEWORK = {
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'PAGE_SIZE': 20,
    'DEFAULT_RENDERER_CLASSES': ['rest_framework.renderers.JSONRenderer'],
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'rest_framework.authentication.TokenAuthentication',
        'rest_framework.authentication.SessionAuthentication',
    ],
}

# ---- 日志 ----
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'verbose': {
            'format': '[{levelname}] {asctime} {module} {message}',
            'style': '{',
        },
        'simple': {
            'format': '[{levelname}] {message}',
            'style': '{',
        },
    },
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
            'formatter': 'simple',
        },
        'file': {
            'class': 'logging.handlers.RotatingFileHandler',
            'filename': BASE_DIR / 'logs' / 'app.log',
            'maxBytes': 1024 * 1024 * 5,  # 5 MB
            'backupCount': 3,
            'formatter': 'verbose',
        },
    },
    'root': {
        'handlers': ['console', 'file'],
        'level': env('LOG_LEVEL'),
    },
    'loggers': {
        'django': {
            'handlers': ['console', 'file'],
            'level': 'INFO',
            'propagate': False,
        },
        'myapp': {
            'handlers': ['console', 'file'],
            'level': 'DEBUG',
            'propagate': False,
        },
    },
}

# ---- AI 服务配置 ----
AI_LLM_ENABLED = env('AI_LLM_ENABLED')
AI_LLM_API_URL = env('AI_LLM_API_URL')
AI_LLM_API_KEY = env('AI_LLM_API_KEY')
AI_LLM_MODEL = env('AI_LLM_MODEL')

# ---- 飞书推送 ----
FEISHU_USER_ID = env('FEISHU_USER_ID')

# ---- AnySearch CLI（数据采集兜底）----
ANYSEARCH_CLI = env('ANYSEARCH_CLI')

# ---- Crawl4AI 自托管渲染服务（空 = 退化为直连 HTML）----
CRAWL4AI_URL = env('CRAWL4AI_URL')
CRAWL4AI_TOKEN = env('CRAWL4AI_TOKEN')

# ---- Firecrawl 云抓取（兜底）----
FIRECRAWL_API_KEY = env('FIRECRAWL_API_KEY')
FIRECRAWL_API_URL = env('FIRECRAWL_API_URL')

# ---- Agent-Reach CLI（多平台读取/搜索）----
AGENT_REACH_CLI = env('AGENT_REACH_CLI')

# ---- 采集限速（每后端最小间隔秒 + 最大并发源数）----
COLLECT_MIN_INTERVAL_SECONDS = env('COLLECT_MIN_INTERVAL_SECONDS')
COLLECT_MAX_WORKERS = env('COLLECT_MAX_WORKERS')

# ---- 生产环境安全（DEBUG=False 时生效）----
if not DEBUG:
    SECURE_SSL_REDIRECT = True
    SECURE_HSTS_SECONDS = 31536000
    SECURE_BROWSER_XSS_FILTER = True
    SECURE_CONTENT_TYPE_NOSNIFF = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    X_FRAME_OPTIONS = 'DENY'
