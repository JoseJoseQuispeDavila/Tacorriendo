import os
import secrets
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DEMO_LOCAL = os.getenv("TACO_ENV", "demo") == "demo"
SECRET_KEY = os.getenv("TACO_SECRET") or (secrets.token_urlsafe(48) if DEMO_LOCAL else "")
DEBUG = False
ALLOWED_HOSTS = os.getenv("TACO_HOSTS", "localhost,127.0.0.1,[::1]").split(",")
PUBLIC_URL = os.getenv("TACO_PUBLIC_URL", "").rstrip("/")
INSTALLED_APPS = [
    "django.contrib.admin", "django.contrib.auth", "django.contrib.contenttypes",
    "django.contrib.sessions", "django.contrib.messages", "django.contrib.staticfiles",
    "operacion",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware", "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware", "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware", "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
ROOT_URLCONF = "tacorriendo.urls"
TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "APP_DIRS": True,
    "OPTIONS": {"context_processors": [
        "django.template.context_processors.request",
        "django.contrib.auth.context_processors.auth",
        "django.contrib.messages.context_processors.messages",
        "operacion.roles.navegacion",
    ]},
}]
WSGI_APPLICATION = "tacorriendo.wsgi.application"
DATABASES = {"default": {
    "ENGINE": "django.db.backends.sqlite3",
    "NAME": os.getenv("TACO_SQLITE_PATH") or BASE_DIR / "tacorriendo.sqlite3",
    "OPTIONS": {"transaction_mode": "IMMEDIATE", "timeout": 15},
    "TEST": {"NAME": os.getenv("TACO_TEST_DB")},
}}
if os.getenv("TACO_DB_NAME"):
    DATABASES["default"] = {
        "ENGINE": "django.db.backends.postgresql", "NAME": os.environ["TACO_DB_NAME"],
        "USER": os.getenv("TACO_DB_USER", ""), "PASSWORD": os.getenv("TACO_DB_PASSWORD", ""),
        "HOST": os.getenv("TACO_DB_HOST", "localhost"), "PORT": os.getenv("TACO_DB_PORT", "5432"),
    }
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
LANGUAGE_CODE = "es-pe"
TIME_ZONE = "America/Lima"
USE_TZ = True
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
LOGIN_URL = "ingreso"
LOGIN_REDIRECT_URL = "inicio"
LOGOUT_REDIRECT_URL = "carta"
SESSION_COOKIE_SECURE = not DEMO_LOCAL
CSRF_COOKIE_SECURE = not DEMO_LOCAL
SECURE_SSL_REDIRECT = not DEMO_LOCAL
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
