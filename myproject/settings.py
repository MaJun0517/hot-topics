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
    # 飞书推送：直连 OpenAPI（app_id+app_secret 换 tenant_access_token），bot 身份发送
    FEISHU_APP_ID=(str, ''),
    FEISHU_APP_SECRET=(str, ''),
    # 目标用户（本应用语境下的 open_id）/ 目标群（chat 推送时回退到 FEISHU_CHAT_ID）
    FEISHU_USER_ID=(str, ''),
    FEISHU_CHAT_ID=(str, ''),
    # 飞书对话中继（manage.py feishu_chat）：模型档位 / 写工具策略(reject|approve) / lark-cli profile 名
    FEISHU_CHAT_MODEL=(str, 'fast'),
    FEISHU_CHAT_WRITE_POLICY=(str, 'reject'),
    FEISHU_CHAT_PROFILE=(str, 'hot_topics'),
    # AnySearch CLI 路径（兜底抓取工具，默认 ~/.claude/skills/anysearch/...）
    ANYSEARCH_CLI=(str, str(Path.home() / '.claude' / 'skills' / 'anysearch' / 'scripts' / 'anysearch_cli.py')),
    # AnySearch API Key（显式传给 subprocess，供 CLI 认证；缺省走 CLI 自身 .env）
    ANYSEARCH_API_KEY=(str, ''),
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
    # RSSHub 自托管 RSS 生成器（空 = rsshub 后端返回 []，走链上下一个）
    RSSHUB_BASE_URL=(str, ''),
    RSSHUB_TOKEN=(str, ''),
    # Playwright 采集后端（未装 playwright 包时优雅降级返回空）
    PLAYWRIGHT_HEADLESS=(bool, True),
    PLAYWRIGHT_SESSION_DIR=(str, str(BASE_DIR / 'sessions')),
    PLAYWRIGHT_TIMEOUT_MS=(int, 30000),
    # 新闻模块：保留窗口（天）
    NEWS_RETENTION_DAYS=(int, 7),
    # AI 分析快照新鲜度窗口（分钟；窗口内 GET 直接展示不重算，过期后用户点按钮重算）
    AI_ANALYSIS_FRESH_MINUTES=(int, 60),
    # AI 工作台（DeepSeek + LangGraph）
    DEEPSEEK_API_KEY=(str, ''),
    DEEPSEEK_BASE_URL=(str, 'https://api.deepseek.com'),
    DEEPSEEK_FAST_MODEL=(str, 'deepseek-v4-flash'),
    DEEPSEEK_REASON_MODEL=(str, 'deepseek-v4-pro'),
    DEEPSEEK_TIMEOUT_SECONDS=(int, 60),
    DEEPSEEK_MAX_TOOL_ROUNDS=(int, 8),
    DEEPSEEK_TEMPERATURE=(float, 0.2),
    AI_CONTEXT_SOFT_TOKENS=(int, 200000),
    AI_CONTEXT_HARD_TOKENS=(int, 600000),
    AI_CONTEXT_RECENT_MESSAGES=(int, 8),
    AI_CONTEXT_SUMMARY_ENABLED=(bool, True),
    AI_MAX_MESSAGES_PER_CONVERSATION=(int, 200),
    AI_DAILY_REQUEST_LIMIT=(int, 200),
    AI_DAILY_TOKEN_LIMIT=(int, 1000000),
    AI_TOOL_RESULT_MAX_CHARS=(int, 6000),
    AI_TOOL_TIMEOUT_SECONDS=(int, 60),
    # 成本估算（元/百万 tokens，含缓存命中价；未列模型用 DEEPSEEK_* 兜底价）
    AI_MODEL_COST_JSON=(dict, {
        'deepseek-v4-flash': {'input_per_m': 1.5, 'output_per_m': 4.5, 'cache_read_per_m': 0.05},
        'deepseek-v4-pro': {'input_per_m': 4.5, 'output_per_m': 13.5, 'cache_read_per_m': 0.15},
    }),
    # 语义检索（pgvector + sentence-transformers）
    EMBEDDING_MODEL=(str, 'BAAI/bge-small-zh-v1.5'),
    EMBEDDING_DIMENSIONS=(int, 512),
    EMBEDDINGS_ENABLED=(bool, True),
    EMBED_BATCH_SIZE=(int, 32),
    EMBED_BACKFILL_CAP=(int, 200),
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
    'django.contrib.postgres',  # pgvector HnswIndex 系统检查依赖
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

# ---- AI 工作台配置（DeepSeek + LangGraph）----
DEEPSEEK_API_KEY = env('DEEPSEEK_API_KEY')
DEEPSEEK_BASE_URL = env('DEEPSEEK_BASE_URL')
DEEPSEEK_FAST_MODEL = env('DEEPSEEK_FAST_MODEL')
DEEPSEEK_REASON_MODEL = env('DEEPSEEK_REASON_MODEL')
DEEPSEEK_TIMEOUT_SECONDS = env('DEEPSEEK_TIMEOUT_SECONDS')
DEEPSEEK_MAX_TOOL_ROUNDS = env('DEEPSEEK_MAX_TOOL_ROUNDS')
DEEPSEEK_TEMPERATURE = env('DEEPSEEK_TEMPERATURE')
AI_CONTEXT_SOFT_TOKENS = env('AI_CONTEXT_SOFT_TOKENS')
AI_CONTEXT_HARD_TOKENS = env('AI_CONTEXT_HARD_TOKENS')
AI_CONTEXT_RECENT_MESSAGES = env('AI_CONTEXT_RECENT_MESSAGES')
AI_CONTEXT_SUMMARY_ENABLED = env('AI_CONTEXT_SUMMARY_ENABLED')
AI_MAX_MESSAGES_PER_CONVERSATION = env('AI_MAX_MESSAGES_PER_CONVERSATION')
AI_DAILY_REQUEST_LIMIT = env('AI_DAILY_REQUEST_LIMIT')
AI_DAILY_TOKEN_LIMIT = env('AI_DAILY_TOKEN_LIMIT')
AI_TOOL_RESULT_MAX_CHARS = env('AI_TOOL_RESULT_MAX_CHARS')
AI_TOOL_TIMEOUT_SECONDS = env('AI_TOOL_TIMEOUT_SECONDS')
AI_MODEL_COST_JSON = env('AI_MODEL_COST_JSON')

# ---- 语义检索（pgvector + sentence-transformers）----
EMBEDDING_MODEL = env('EMBEDDING_MODEL')
EMBEDDING_DIMENSIONS = env('EMBEDDING_DIMENSIONS')
EMBEDDINGS_ENABLED = env('EMBEDDINGS_ENABLED')
EMBED_BATCH_SIZE = env('EMBED_BATCH_SIZE')
EMBED_BACKFILL_CAP = env('EMBED_BACKFILL_CAP')

# ---- 飞书推送（直连 OpenAPI）----
FEISHU_APP_ID = env('FEISHU_APP_ID')
FEISHU_APP_SECRET = env('FEISHU_APP_SECRET')
FEISHU_USER_ID = env('FEISHU_USER_ID')
FEISHU_CHAT_ID = env('FEISHU_CHAT_ID')

# ---- 飞书对话中继 ----
FEISHU_CHAT_MODEL = env('FEISHU_CHAT_MODEL')
FEISHU_CHAT_WRITE_POLICY = env('FEISHU_CHAT_WRITE_POLICY')
FEISHU_CHAT_PROFILE = env('FEISHU_CHAT_PROFILE')

# ---- AnySearch CLI（数据采集兜底）----
ANYSEARCH_CLI = env('ANYSEARCH_CLI')
ANYSEARCH_API_KEY = env('ANYSEARCH_API_KEY')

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

# ---- RSSHub（自托管 RSS 生成器，扩新闻源）----
RSSHUB_BASE_URL = env('RSSHUB_BASE_URL')
RSSHUB_TOKEN = env('RSSHUB_TOKEN')

# ---- Playwright 采集后端 ----
PLAYWRIGHT_HEADLESS = env('PLAYWRIGHT_HEADLESS')
PLAYWRIGHT_SESSION_DIR = env('PLAYWRIGHT_SESSION_DIR')
PLAYWRIGHT_TIMEOUT_MS = env('PLAYWRIGHT_TIMEOUT_MS')

# ---- 新闻模块 ----
NEWS_RETENTION_DAYS = env('NEWS_RETENTION_DAYS')

# ---- AI 分析（首页趋势解读快照）----
AI_ANALYSIS_FRESH_MINUTES = env('AI_ANALYSIS_FRESH_MINUTES')

# ---- 生产环境安全（DEBUG=False 时生效）----
if not DEBUG:
    SECURE_SSL_REDIRECT = True
    SECURE_HSTS_SECONDS = 31536000
    SECURE_BROWSER_XSS_FILTER = True
    SECURE_CONTENT_TYPE_NOSNIFF = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    X_FRAME_OPTIONS = 'DENY'
