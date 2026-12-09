"""
Production settings for BugTrack AI (Render + Neon + Cloudflare Pages + Supabase Storage).
"""

import os
from django.core.exceptions import ImproperlyConfigured

from .base import *

DEBUG = False

# Require a genuine production secret key
_INSECURE_DEFAULT_KEY = 'django-insecure-bugtrack-dev-key'
if not SECRET_KEY or SECRET_KEY == _INSECURE_DEFAULT_KEY:
    raise ImproperlyConfigured(
        'DJANGO_SECRET_KEY must be set to a strong unique value in production.'
    )

# Automatically allow Render's external hostname if present alongside DJANGO_ALLOWED_HOSTS
render_hostname = os.environ.get('RENDER_EXTERNAL_HOSTNAME')
if render_hostname and render_hostname not in ALLOWED_HOSTS:
    ALLOWED_HOSTS = [*ALLOWED_HOSTS, render_hostname]

# Production Security Requirements
SECURE_BROWSER_XSS_FILTER = True
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = 'DENY'

# Required behind Render's TLS-terminating reverse proxy so SECURE_SSL_REDIRECT doesn't loop
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
SECURE_SSL_REDIRECT = env.bool('DJANGO_SECURE_SSL_REDIRECT', default=True)
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
JWT_COOKIE_SECURE = True

SECURE_HSTS_SECONDS = 31536000  # 1 year
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True

# Static files via WhiteNoise
STORAGES = {
    'default': {
        'BACKEND': 'django.core.files.storage.FileSystemStorage',
    },
    'staticfiles': {
        'BACKEND': 'whitenoise.storage.CompressedManifestStaticFilesStorage',
    },
}
