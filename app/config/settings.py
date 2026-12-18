"""설정. 값은 모두 환경 변수에서 읽어요 (app/README.md의 약속).

APP_ENV
  local      : 내 컴퓨터 (docker compose). 코드가 바뀌면 바로 다시 읽고, 첨부파일은 컨테이너 볼륨에 둬요.
  production : AWS ECS. HTTPS 쿠키, 첨부파일은 S3(UPLOAD_BUCKET).
"""
import os
from pathlib import Path
from urllib.parse import urlparse

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent


def env(name, default=None):
    value = os.environ.get(name)
    return default if value in (None, "") else value


APP_ENV = env("APP_ENV", "local")
IS_PROD = APP_ENV == "production"
DEBUG = env("DJANGO_DEBUG", "1" if APP_ENV == "local" else "0") == "1"

SECRET_KEY = env("SESSION_SECRET")
if not SECRET_KEY:
    if IS_PROD:
        raise ImproperlyConfigured("SESSION_SECRET 환경 변수가 필요해요.")
    SECRET_KEY = "local-only-not-secret"

PUBLIC_BASE_URL = env("PUBLIC_BASE_URL", "http://localhost:8080").rstrip("/")
_public = urlparse(PUBLIC_BASE_URL)
ALLOWED_HOSTS = [h for h in {_public.hostname, "localhost", "127.0.0.1", "app"} if h]
ALLOWED_HOSTS += [h.strip() for h in env("EXTRA_ALLOWED_HOSTS", "").split(",") if h.strip()]
CSRF_TRUSTED_ORIGINS = [f"{_public.scheme}://{_public.netloc}"]

INSTALLED_APPS = [
    "core.admin_apps.KwlsfAdminConfig",  # 관리자 화면 (첫 화면과 메뉴 순서를 바꾼 판)
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "core",
    "accounts",
    "edu",
    "community",
]

MIDDLEWARE = [
    "core.middleware.HealthCheckMiddleware",  # 맨 앞: 로드밸런서 상태 확인은 주소 검사 없이 200
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "HOST": env("DB_HOST", "db"),
        "PORT": env("DB_PORT", "5432"),
        "NAME": env("DB_NAME", "kwlsf"),
        "USER": env("DB_USER", "kwlsf"),
        "PASSWORD": env("DB_PASSWORD", ""),
        "CONN_MAX_AGE": 60,
        "CONN_HEALTH_CHECKS": True,  # RDS 비밀번호가 바뀌거나 연결이 끊겨도 다시 붙어요
        "OPTIONS": {"sslmode": env("DB_SSLMODE", "prefer")},
    }
}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 8}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "ko-kr"
TIME_ZONE = "Asia/Seoul"
USE_I18N = True
USE_TZ = True
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# 관리자 화면의 CSS, JS. 로드밸런서가 /api/* 를 app으로 보내므로 그 아래에 둬요.
STATIC_URL = "/api/static/"
# 이미지를 만들 때 /srv/static 에 모아 둬요 (코드 폴더 밖이라 내 컴퓨터에서 ./app 을 연결해도 가려지지 않아요)
STATIC_ROOT = Path(env("STATIC_ROOT", str(BASE_DIR / "staticfiles")))

# 첨부파일
UPLOAD_BUCKET = env("UPLOAD_BUCKET")
if UPLOAD_BUCKET:
    STORAGES = {
        "default": {
            "BACKEND": "storages.backends.s3.S3Storage",
            "OPTIONS": {
                "bucket_name": UPLOAD_BUCKET,
                "region_name": env("AWS_REGION", "ap-northeast-2"),
                "default_acl": None,
                "querystring_auth": True,  # 버킷은 비공개, 내려받을 때 기한 있는 주소를 만들어요
                "querystring_expire": 600,
                "file_overwrite": False,
            },
        },
        "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
    }
else:
    STORAGES = {
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
    }
MEDIA_URL = "/api/media/"
MEDIA_ROOT = Path(env("MEDIA_ROOT", str(BASE_DIR / "media")))
FILE_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024
DATA_UPLOAD_MAX_MEMORY_SIZE = 12 * 1024 * 1024

# 로그인 세션은 DB에 둬요 (ECS 작업이 2개 이상이어도 로그인이 유지돼요)
SESSION_ENGINE = "django.contrib.sessions.backends.db"
SESSION_COOKIE_AGE = 60 * 60 * 24 * 14
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_HTTPONLY = False  # 화면의 JS가 읽어서 X-CSRFToken 헤더로 보내요
CSRF_FAILURE_VIEW = "core.views.csrf_failure"

# 로드밸런서 뒤에서 HTTPS 여부를 알아요
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
USE_X_FORWARDED_HOST = False
if _public.scheme == "https":
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "SAMEORIGIN"

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": "INFO"},
}
