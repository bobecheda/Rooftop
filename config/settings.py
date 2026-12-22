"""
Django settings for the hostel hotspot project.

Secrets and machine-specific values come from the .env file, never from this file.
"""
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


# Security
SECRET_KEY = os.environ["SECRET_KEY"]
DEBUG = os.getenv("DEBUG", "False") == "True"
ALLOWED_HOSTS = os.getenv("ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")


# Applications
INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django_q",
    "hotspot",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "hotspot.middleware.HideAdminFromHotspot",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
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
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"


# Database: PostgreSQL, using the restricted hotspot_app user
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.environ["DB_NAME"],
        "USER": os.environ["DB_USER"],
        "PASSWORD": os.environ["DB_PASSWORD"],
        "HOST": os.getenv("DB_HOST", "localhost"),
        "PORT": os.getenv("DB_PORT", "5432"),
    }
}


# Operator password rules
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]


# Language and time: stored in UTC, shown in Kenyan time
LANGUAGE_CODE = "en-us"
TIME_ZONE = "Africa/Nairobi"
USE_I18N = True
USE_TZ = True


# Static files (CSS, JavaScript, images)
STATIC_URL = "static/"


# MikroTik router
ROUTER_HOST = os.getenv("ROUTER_HOST", "192.168.88.1")
ROUTER_USER = os.getenv("ROUTER_USER", "backend")
ROUTER_PASSWORD = os.getenv("ROUTER_PASSWORD", "")
HOTSPOT_NETWORK = os.getenv("HOTSPOT_NETWORK", "10.10.10.0/24")  # where students are


# Payments: the simulator is for testing and demos only (FR20). Off unless .env turns it on.
PAYMENT_SIMULATOR = os.getenv("PAYMENT_SIMULATOR", "False") == "True"


# Background worker (django-q2). Jobs are kept in PostgreSQL, so no extra server is needed.
Q_CLUSTER = {
    "name": "hotspot",
    "orm": "default",
    "workers": 1,
    "timeout": 50,  # stop a stuck job before the next one is due
    "retry": 120,
    "max_attempts": 1,  # the job runs again every minute anyway
    "catch_up": False,  # after a break, run once instead of once per missed minute
    "save_limit": 100,
}
