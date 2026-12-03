"""
Django settings for the Reimbursement Management System.

Kept deliberately small: this is a JSON API only (no admin, no templates).
"""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

# Local development only - never use this key in production.
SECRET_KEY = "dev-only-secret-key-change-me"
DEBUG = True
# "backend" is the service name used inside Docker Compose.
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "testserver", "backend"]

INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "django.contrib.auth",
    "rest_framework",
    "claims",
]

MIDDLEWARE = [
    "django.middleware.common.CommonMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        # Docker sets DB_PATH to a volume so data survives restarts.
        "NAME": os.environ.get("DB_PATH", BASE_DIR / "db.sqlite3"),
        "OPTIONS": {
            # Wait up to 20s for a lock instead of failing straight away.
            "timeout": 20,
            # Take the write lock at the start of each transaction, so two
            # requests can't both read old data and then both write.
            "transaction_mode": "IMMEDIATE",
        },
    }
}

USE_TZ = True
TIME_ZONE = "UTC"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

REST_FRAMEWORK = {
    # Login is mocked with an X-User-Id header (see claims/auth.py),
    # so Django's own authentication is switched off.
    "DEFAULT_AUTHENTICATION_CLASSES": [],
    "DEFAULT_PERMISSION_CLASSES": [],
    "UNAUTHENTICATED_USER": None,
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
}

# Business rules
MAX_CLAIM_AMOUNT = 500000  # ₹5,00,000 per claim
