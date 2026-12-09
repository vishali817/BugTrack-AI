"""
Base Django settings for BugTrack AI.
Shared across development and production environments.
"""

from datetime import timedelta
from pathlib import Path
import os
import environ

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent.parent

# Initialize environment variables
env = environ.Env()
env_file = BASE_DIR / '.env'
if env_file.exists():
    environ.Env.read_env(str(env_file))

SECRET_KEY = env('DJANGO_SECRET_KEY', default='django-insecure-bugtrack-dev-key')
DEBUG = env.bool('DJANGO_DEBUG', default=False)
ALLOWED_HOSTS = env.list('DJANGO_ALLOWED_HOSTS', default=['localhost', '127.0.0.1'])

# Application definition
DJANGO_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
]

THIRD_PARTY_APPS = [
    'rest_framework',
    'rest_framework_simplejwt',
    'rest_framework_simplejwt.token_blacklist',
    'corsheaders',
]

LOCAL_APPS = [
    'apps.common',
    'apps.users',
    'apps.projects',
    'apps.issues',
    'apps.analytics',
    'apps.ai_assistant',
    'apps.github_sync',
]

INSTALLED_APPS = DJANGO_APPS + THIRD_PARTY_APPS + LOCAL_APPS

MIDDLEWARE = [
    'corsheaders.middleware.CorsMiddleware',
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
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

WSGI_APPLICATION = 'config.wsgi.application'
ASGI_APPLICATION = 'config.asgi.application'

# Database Configuration (PostgreSQL primary)
DATABASES = {
    'default': env.db(
        'DATABASE_URL',
        default='postgres://bugtrack_user:bugtrack_secret_pass@localhost:5432/bugtrack_db'
    )
}
DATABASES['default']['CONN_MAX_AGE'] = env.int('DB_CONN_MAX_AGE', default=60)
DATABASES['default']['CONN_HEALTH_CHECKS'] = True

# Explicit test database — pytest-django will use this name when creating/reusing
# the test DB. The user must run `ALTER ROLE bugtrack_user CREATEDB;` once as
# postgres superuser, OR pre-create test_bugtrack_db and grant ownership:
#   CREATE DATABASE test_bugtrack_db OWNER bugtrack_user;
DATABASES['default']['TEST'] = {
    'NAME': 'test_bugtrack_db',
}

# Custom User Model (Defined in apps.users)
AUTH_USER_MODEL = 'users.User'

# Password validation
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator', 'OPTIONS': {'min_length': 8}},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

# Internationalization
LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'UTC'
USE_I18N = True
USE_TZ = True

# Static files (CSS, JavaScript, Images)
STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'

# Protected Media Files (Attachments)
MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'
ATTACHMENT_STORAGE_BACKEND = env('ATTACHMENT_STORAGE_BACKEND', default='local').lower()
PROTECTED_ATTACHMENTS_ROOT = Path(
    env('PROTECTED_ATTACHMENTS_ROOT', default=str(MEDIA_ROOT / 'protected_attachments'))
)

# Supabase Storage (S3-Compatible) Attachment Storage Configuration
SUPABASE_S3_ENDPOINT_URL = env('SUPABASE_S3_ENDPOINT_URL', default='')
SUPABASE_S3_REGION = env('SUPABASE_S3_REGION', default='')
SUPABASE_S3_ACCESS_KEY_ID = env('SUPABASE_S3_ACCESS_KEY_ID', default='')
SUPABASE_S3_SECRET_ACCESS_KEY = env('SUPABASE_S3_SECRET_ACCESS_KEY', default='')
SUPABASE_S3_BUCKET_NAME = env('SUPABASE_S3_BUCKET_NAME', default='bugtrack-ai-attachments')

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# Django REST Framework Configuration
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': (
        'rest_framework_simplejwt.authentication.JWTAuthentication',
    ),
    'DEFAULT_PERMISSION_CLASSES': (
        'rest_framework.permissions.IsAuthenticated',
    ),
    'DEFAULT_PAGINATION_CLASS': 'apps.common.pagination.StandardResultsSetPagination',
    'PAGE_SIZE': 20,
    'EXCEPTION_HANDLER': 'apps.common.exceptions.custom_exception_handler',
}

# SimpleJWT Settings
ACCESS_TOKEN_LIFETIME = timedelta(minutes=env.int('JWT_ACCESS_TOKEN_LIFETIME_MINUTES', default=15))
REFRESH_TOKEN_LIFETIME = timedelta(days=env.int('JWT_REFRESH_TOKEN_LIFETIME_DAYS', default=7))

SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': ACCESS_TOKEN_LIFETIME,
    'REFRESH_TOKEN_LIFETIME': REFRESH_TOKEN_LIFETIME,
    'ROTATE_REFRESH_TOKENS': True,
    'BLACKLIST_AFTER_ROTATION': True,
    'UPDATE_LAST_LOGIN': True,
    'ALGORITHM': 'HS256',
    'SIGNING_KEY': SECRET_KEY,
    'AUTH_HEADER_TYPES': ('Bearer',),
    'USER_ID_FIELD': 'id',
    'USER_ID_CLAIM': 'user_id',
}

# Refresh Token Cookie Settings
JWT_COOKIE_NAME = 'refresh_token'
JWT_COOKIE_SECURE = not DEBUG  # True in production (HTTPS)
JWT_COOKIE_HTTPONLY = True
JWT_COOKIE_SAMESITE = env('JWT_COOKIE_SAMESITE', default='Strict')
JWT_COOKIE_DOMAIN = env('JWT_COOKIE_DOMAIN', default=None) or None
JWT_COOKIE_PATH = '/api/v1/auth/'

# CORS & CSRF Settings
CORS_ALLOWED_ORIGINS = env.list(
    'CORS_ALLOWED_ORIGINS',
    default=['http://localhost:5173', 'http://127.0.0.1:5173']
)
CORS_ALLOW_CREDENTIALS = True

CSRF_TRUSTED_ORIGINS = env.list(
    'CSRF_TRUSTED_ORIGINS',
    default=['http://localhost:5173', 'http://127.0.0.1:5173']
)
CSRF_COOKIE_HTTPONLY = False  # Allows Axios to read csrftoken cookie to set X-CSRFToken header
CSRF_COOKIE_SAMESITE = env('CSRF_COOKIE_SAMESITE', default='Lax')
CSRF_COOKIE_DOMAIN = env('CSRF_COOKIE_DOMAIN', default=None) or None
CSRF_COOKIE_SECURE = not DEBUG

# GitHub Integration Encryption Key
GITHUB_ENCRYPTION_KEY = env('GITHUB_ENCRYPTION_KEY', default='dGhpcy1pcy1hLWRldmVsb3BtZW50LWZlcm5ldC1rZXktMzJieXRlcz0=')

# AI Similarity Thresholds
SIMILARITY_DUPLICATE_THRESHOLD = env.float('SIMILARITY_DUPLICATE_THRESHOLD', default=0.75)
SIMILARITY_RELATED_THRESHOLD = env.float('SIMILARITY_RELATED_THRESHOLD', default=0.55)
