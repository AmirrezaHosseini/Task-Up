import os
from pathlib import Path
import secrets

ROOT = Path(__file__).resolve().parents[3]
LOCAL = ROOT / ".local"
LOCAL.mkdir(exist_ok=True)


def secret(key):
    if os.getenv(key):
        return os.environ[key]
    file = LOCAL / key
    if not file.exists():
        file.write_text(secrets.token_urlsafe(48))
    return file.read_text().strip()


SECRET_KEY = secret("DJANGO_SECRET_KEY")
DEBUG = os.getenv("DJANGO_DEBUG", "0") == "1"
TELEGRAM_USERNAME = os.getenv("TELEGRAM_BOT_USERNAME", "").strip().lstrip("@")
TELEGRAM_WEBHOOK_SECRET = os.getenv("TELEGRAM_WEBHOOK_SECRET", "")
TELEGRAM_BOT_ID = int(os.getenv("TELEGRAM_BOT_ID") or 0)
ALLOWED_HOSTS = os.getenv("ALLOWED_HOSTS", "localhost,127.0.0.1,testserver").split(",")
INSTALLED_APPS = [
    "django.contrib.auth", "django.contrib.contenttypes", "django.contrib.sessions",
    "rest_framework", "team",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
ROOT_URLCONF = "config.urls"
STATIC_URL = "/static/"
MEDIA_URL = "/media/"
DATABASES = {"default": {
    "ENGINE": "django.db.backends.postgresql",
    "NAME": os.getenv("PGDATABASE", "clickup"),
    "USER": os.getenv("PGUSER", "clickup"),
    "PASSWORD": secret("PGPASSWORD"),
    "HOST": os.getenv("PGHOST", "127.0.0.1"),
    "PORT": os.getenv("PGPORT", "55438"),
    "CONN_MAX_AGE": 60,
}}
LANGUAGE_CODE = "fa"
TIME_ZONE = "Asia/Tehran"
USE_TZ = True
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = os.getenv("HTTPS_ONLY") == "1"
if os.getenv("TRUST_HTTPS_PROXY") == "1":
    # Compose exposes only Caddy, which overwrites this header on every request.
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SESSION_COOKIE_NAME = "cu_session"
CSRF_COOKIE_NAME = "cu_csrf"
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["rest_framework.authentication.SessionAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_THROTTLE_RATES": {"anon": "30/min"},
}
