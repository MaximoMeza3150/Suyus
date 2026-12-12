"""Configuración del proyecto Banco de Ejercicios."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

# En Render existe la variable RENDER; en tu PC no.
EN_RENDER = "RENDER" in os.environ

# DEBUG: activo en tu PC, apagado en Render (se puede forzar con la variable DEBUG).
DEBUG = os.environ.get("DEBUG", "False" if EN_RENDER else "True").lower() in ("1", "true", "si", "yes")

# SECRET_KEY: en Render se toma de la variable de entorno SECRET_KEY.
SECRET_KEY = os.environ.get("SECRET_KEY") or "solo-para-desarrollo-local-no-usar-en-produccion"
if EN_RENDER and not os.environ.get("SECRET_KEY"):
    import warnings
    warnings.warn("Falta la variable SECRET_KEY en Render: se está usando una clave insegura.")

ALLOWED_HOSTS = ["localhost", "127.0.0.1"]
CSRF_TRUSTED_ORIGINS = []
_host_render = os.environ.get("RENDER_EXTERNAL_HOSTNAME")
if _host_render:
    ALLOWED_HOSTS.append(_host_render)
    CSRF_TRUSTED_ORIGINS.append("https://" + _host_render)

if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "core",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "core.middleware.ColegioActivoMiddleware",
]

ROOT_URLCONF = "config.urls"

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
                "core.context_processors.datos_usuario",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

import dj_database_url

DATABASES = {
    "default": dj_database_url.config(
        default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}",
        conn_max_age=600,
    )
}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
     "OPTIONS": {"min_length": 4}},
]

LANGUAGE_CODE = "es-pe"
TIME_ZONE = "America/Lima"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

LOGIN_URL = "/acceder/"
LOGIN_REDIRECT_URL = "/"
LOGOUT_REDIRECT_URL = "/acceder/"

# Datos del colegio (se muestran en la barra superior y en la pantalla de ingreso)
COLEGIO = "Institución Educativa #54182"
UGEL = "UGEL Chincheros"
ANIO_LECTIVO = "2026"

# Cantidad de aciertos seguidos necesarios para subir de nivel
ACIERTOS_PARA_SUBIR = 10
