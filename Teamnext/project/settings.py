"""
Django settings for project.
"""

from pathlib import Path
import os
import dj_database_url
from dotenv import load_dotenv

# Load variables from .env file into environment (local dev only)
load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = os.environ.get('SECRET_KEY', 'django-insecure-temp-key-change-this')

# Reads DEBUG from environment — set to "False" on Render, "True" locally
DEBUG = os.environ.get('DEBUG', 'True') == 'True'

allowed_hosts_env = os.environ.get("ALLOWED_HOSTS")
if allowed_hosts_env:
    ALLOWED_HOSTS = [h.strip() for h in allowed_hosts_env.split(",") if h.strip()]
else:
    ALLOWED_HOSTS = [
        "127.0.0.1",
        "localhost",
        "testserver",
        "teamnexterp.com",
        "www.teamnexterp.com",
        ".onrender.com"
    ]

# Tell Django it's behind a proxy (Required for Render HTTPS)
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
USE_X_FORWARDED_HOST = True
USE_X_FORWARDED_PORT = True

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.sitemaps',
    'django.contrib.staticfiles',
    'myapp',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'project.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'myapp' / 'Templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'project.wsgi.application'

import sys
from django.core.exceptions import ImproperlyConfigured

# ============================================================
# Environment Profile & Operational Mode
# ============================================================
DJANGO_ENV = os.environ.get('DJANGO_ENV', 'production' if not DEBUG else 'development').lower()
is_testing = 'test' in sys.argv

# ============================================================
# Database Configuration & Persistence Layer
# ============================================================
# 1. Primary strategy: Check DATABASE_URL (12-Factor App standard on Render)
# 2. Secondary strategy: Check individual DB_* environment variables
# 3. Development fallback: Local SQLite store (Strictly forbidden in Production)
db_conn_max_age = int(os.environ.get('DB_CONN_MAX_AGE', 600))
allow_sqlite_override = os.environ.get('ALLOW_SQLITE_IN_PRODUCTION', 'False').lower() in ('true', '1')

if os.environ.get('DATABASE_URL'):
    DATABASES = {
        'default': dj_database_url.config(
            default=os.environ.get('DATABASE_URL'),
            conn_max_age=db_conn_max_age,
            conn_health_checks=True,
            ssl_require=os.environ.get('DATABASE_URL', '').startswith(('postgres://', 'postgresql://'))
        )
    }
elif os.environ.get('DB_NAME') and (os.environ.get('DB_HOST') or os.environ.get('DB_USER')):
    engine = os.environ.get('DB_ENGINE', 'django.db.backends.postgresql')
    DATABASES = {
        'default': {
            'ENGINE': engine,
            'NAME': os.environ.get('DB_NAME'),
            'USER': os.environ.get('DB_USER', ''),
            'PASSWORD': os.environ.get('DB_PASSWORD', ''),
            'HOST': os.environ.get('DB_HOST', 'localhost'),
            'PORT': os.environ.get('DB_PORT', '5432' if 'postgres' in engine else '3306'),
            'CONN_MAX_AGE': db_conn_max_age,
            'CONN_HEALTH_CHECKS': True,
        }
    }
else:
    # Fail immediately if production without persistent PostgreSQL
    if (DJANGO_ENV == 'production' or not DEBUG) and not is_testing and not allow_sqlite_override:
        raise ImproperlyConfigured(
            "\n" + "=" * 78 + "\n"
            "CRITICAL PERSISTENCE FAILURE: TeamNext ERP is running in PRODUCTION without DATABASE_URL!\n"
            "Silent fallback to SQLite in production is strictly disabled to prevent data loss.\n"
            "Render web service filesystems are ephemeral: any restart or redeploy would erase your data.\n\n"
            "ACTION REQUIRED:\n"
            "1. Attach a persistent PostgreSQL database on Render (starter plan or higher).\n"
            "2. Set the DATABASE_URL environment variable in your Render dashboard.\n"
            "3. If testing locally in development mode, set DEBUG=True and DJANGO_ENV=development in .env.\n"
            + "=" * 78
        )

    sqlite_path = os.environ.get('SQLITE_PATH')
    sqlite_file = Path(sqlite_path) if sqlite_path else (BASE_DIR / 'db.sqlite3')
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': sqlite_file,
            'CONN_MAX_AGE': 0,
        }
    }

# Explicit test database isolation so testing never writes to production database
DATABASES['default']['TEST'] = {
    'NAME': 'test_teamnext_db',
    'CHARSET': 'utf8',
}

# Critical Production Persistence Safety Guard
active_engine = DATABASES['default'].get('ENGINE', '')
if (DJANGO_ENV == 'production' or not DEBUG) and not is_testing and not allow_sqlite_override:
    if 'sqlite' in active_engine:
        raise ImproperlyConfigured(
            f"CRITICAL CONFIGURATION ERROR: Production database engine must be PostgreSQL (e.g. django.db.backends.postgresql), "
            f"but '{active_engine}' was configured. Ephemeral SQLite is strictly prohibited in production."
        )

# ============================================================
# Database Backup, Retention & Disaster Recovery Configuration
# ============================================================
BACKUP_DIR = Path(os.environ.get('BACKUP_DIR', BASE_DIR / 'backups'))
BACKUP_RETENTION_DAYS = int(os.environ.get('BACKUP_RETENTION_DAYS', 30))
WEEKLY_BACKUP_RETENTION = int(os.environ.get('WEEKLY_BACKUP_RETENTION', 12))
MONTHLY_BACKUP_RETENTION = int(os.environ.get('MONTHLY_BACKUP_RETENTION', 12))

# Optional Remote Object Storage (S3 / Cloud Storage / MinIO) for Disaster Recovery
BACKUP_S3_BUCKET = os.environ.get('BACKUP_S3_BUCKET', '')
BACKUP_S3_KEY = os.environ.get('BACKUP_S3_KEY', '')
BACKUP_S3_SECRET = os.environ.get('BACKUP_S3_SECRET', '')
BACKUP_S3_REGION = os.environ.get('BACKUP_S3_REGION', 'us-east-1')
BACKUP_S3_ENDPOINT = os.environ.get('BACKUP_S3_ENDPOINT', '')


AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]

LANGUAGE_CODE = 'en-us'

TIME_ZONE = 'UTC'

USE_I18N = True

USE_TZ = True

STATIC_URL = '/static/'
STATIC_ROOT = os.path.join(BASE_DIR, 'staticfiles')

MEDIA_URL = '/media/'
MEDIA_ROOT = os.path.join(BASE_DIR, 'media')

# Use CompressedStaticFilesStorage to avoid crashes if manifest is missing on Render
STATICFILES_STORAGE = 'whitenoise.storage.CompressedStaticFilesStorage'

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

csrf_origins_env = os.environ.get("CSRF_TRUSTED_ORIGINS")
if csrf_origins_env:
    CSRF_TRUSTED_ORIGINS = [o.strip() for o in csrf_origins_env.split(",") if o.strip()]
else:
    CSRF_TRUSTED_ORIGINS = [
        "https://teamnexterp.com",
        "https://www.teamnexterp.com",
        "https://*.onrender.com"
    ]

# ============================================================
# Email Settings — all values read from environment variables
# ============================================================
EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"

EMAIL_HOST = os.environ.get("EMAIL_HOST", "smtp-relay.brevo.com")
EMAIL_PORT = int(os.environ.get("EMAIL_PORT", 587))
EMAIL_HOST_USER = os.environ.get("EMAIL_HOST_USER")
EMAIL_HOST_PASSWORD = os.environ.get("EMAIL_HOST_PASSWORD")
EMAIL_USE_TLS = os.environ.get("EMAIL_USE_TLS", "True") == "True"
EMAIL_USE_SSL = os.environ.get("EMAIL_USE_SSL", "False") == "True"
EMAIL_TIMEOUT = 30

DEFAULT_FROM_EMAIL = os.environ.get("DEFAULT_FROM_EMAIL") or EMAIL_HOST_USER or "welcome@teamnexterp.com"

# ============================================================
# Enterprise Security & Header Hardening
# ============================================================
SECURE_BROWSER_XSS_FILTER = True
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = 'DENY'
SECURE_REFERRER_POLICY = 'strict-origin-when-cross-origin'

if not DEBUG:
    SECURE_SSL_REDIRECT = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = 31536000
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True

# Static asset performance & caching (1 year for immutable assets)
WHITENOISE_MAX_AGE = 31536000 if not DEBUG else 0

# ============================================================
# Session settings for enterprise reliability & security
# ============================================================
SESSION_SAVE_EVERY_REQUEST = True
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = 'Lax'
SESSION_EXPIRE_AT_BROWSER_CLOSE = False  # Allows set_expiry() and remember-me persistence
SESSION_COOKIE_AGE = 2592000  # 30 days default session duration

# ============================================================
# Logging — prints ALL errors including email errors to Render logs
# ============================================================
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'verbose': {
            'format': '{levelname} {asctime} {module} {process:d} {thread:d} {message}',
            'style': '{',
        },
    },
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
            'formatter': 'verbose',
        },
    },
    'root': {
        'handlers': ['console'],
        'level': 'WARNING',
    },
    'loggers': {
        'django': {
            'handlers': ['console'],
            'level': 'INFO',
            'propagate': False,
        },
        'django.request': {
            'handlers': ['console'],
            'level': 'ERROR',
            'propagate': False,
        },
        'django.security': {
            'handlers': ['console'],
            'level': 'ERROR',
            'propagate': False,
        },
        # This will log ALL email errors to Render logs
        'django.core.mail': {
            'handlers': ['console'],
            'level': 'DEBUG',
            'propagate': False,
        },
        # This logs your app's print() and errors
        'myapp': {
            'handlers': ['console'],
            'level': 'DEBUG',
            'propagate': False,
        },
    },
}