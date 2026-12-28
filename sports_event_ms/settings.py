"""Django 配置。

数据库连接、密钥等随环境变化的取值一律取自环境变量（产品方案 3.5 节），不写进代码；
本地开发时从项目根的 .env 读取，该文件不入库，变量说明见 .env.example。
"""

import os
from datetime import timedelta
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env")


def _flag(name):
    """读取布尔型环境变量"""
    return os.environ.get(name, "").strip().lower() in ("1", "true", "yes")


def _list(name):
    """读取逗号分隔的环境变量"""
    return [item.strip() for item in os.environ.get(name, "").split(",") if item.strip()]


DEBUG = _flag("DJANGO_DEBUG")

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "")
if not SECRET_KEY:
    if not DEBUG:
        raise ImproperlyConfigured("非 DEBUG 模式必须通过环境变量 DJANGO_SECRET_KEY 提供密钥")
    # 仅供本地开发使用，开启 DEBUG 时才允许缺省
    SECRET_KEY = "dev-only-insecure-key-sports-event-ms"

ALLOWED_HOSTS = _list("DJANGO_ALLOWED_HOSTS") or (["127.0.0.1", "localhost"] if DEBUG else [])
# 部署在集群里时，容器编排的探针直接访问 Pod 的地址，请求头里的主机名是 Pod 的 IP（由清单注入）
if os.environ.get("POD_IP"):
    ALLOWED_HOSTS.append(os.environ["POD_IP"])

# 部署在 TLS 终止的反向代理后面：入口以 HTTPS 对外，在集群内以 HTTP 转给 Nginx 与 Django，
# 并用 X-Forwarded-Proto 传来请求原本的协议。按它判断请求是否为 HTTPS；本地开发没有这层代理。
SECURE_PROXY_SSL_HEADER = None if DEBUG else ("HTTP_X_FORWARDED_PROTO", "https")

# 后台功能由前端控制台实现，不使用 Django 自带的 admin

INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "rest_framework",
    "rest_framework_simplejwt.token_blacklist",
    "apps.common",
    "apps.accounts",
    "apps.events",
    "apps.registrations",
    "apps.schedules",
    "apps.results",
    "apps.notices",
    "apps.exports",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.common.CommonMiddleware",
    # 接口只返回 JSON、不嵌入别人的页面：禁止被嵌进框架页
    # （X-Content-Type-Options 由上面的 SecurityMiddleware 带上）
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "sports_event_ms.urls"

TEMPLATES = []

WSGI_APPLICATION = "sports_event_ms.wsgi.application"

# 本项目独立的数据库与数据库账号（产品方案 3.5 节）
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.mysql",
        "NAME": os.environ["DB_NAME"],
        "USER": os.environ["DB_USER"],
        "PASSWORD": os.environ["DB_PASSWORD"],
        "HOST": os.environ["DB_HOST"],
        "PORT": os.environ.get("DB_PORT", "3306"),
        "OPTIONS": {"charset": "utf8mb4"},
    },
}

# 密码策略：至少 8 位，且同时包含字母和数字（注册页的提示）
AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "apps.accounts.validators.MinimumLengthValidator",
        "OPTIONS": {"min_length": 8},
    },
    {"NAME": "apps.accounts.validators.LetterAndDigitValidator"},
]

# 接口只用 JSON 交换数据，没有服务端渲染的页面
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["apps.accounts.authentication.UserJWTAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_RENDERER_CLASSES": ["apps.common.renderers.UnifiedJSONRenderer"],
    "DEFAULT_PARSER_CLASSES": ["rest_framework.parsers.JSONParser"],
    "DEFAULT_PAGINATION_CLASS": "apps.common.pagination.StandardPagination",
    "PAGE_SIZE": 10,
    "EXCEPTION_HANDLER": "apps.common.handlers.exception_handler",
    "TEST_REQUEST_DEFAULT_FORMAT": "json",
}

SIMPLE_JWT = {
    # 方案未设刷新接口，访问令牌的有效期取一个工作日的长度
    "ACCESS_TOKEN_LIFETIME": timedelta(hours=12),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=1),
    "AUTH_HEADER_TYPES": ("Bearer",),
    # 使用带吊销能力的令牌类，退出登录时把令牌写入黑名单
    "AUTH_TOKEN_CLASSES": ("apps.accounts.tokens.AccessToken",),
    "UPDATE_LAST_LOGIN": False,
}

AUTH_USER_MODEL = "accounts.User"

LANGUAGE_CODE = "zh-hans"

TIME_ZONE = "Asia/Shanghai"

USE_I18N = True

USE_TZ = True

STATIC_URL = "static/"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
