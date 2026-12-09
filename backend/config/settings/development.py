"""
Development settings for BugTrack AI.
"""

from .base import *

DEBUG = True

# Allow cookies over local HTTP in development even if DJANGO_DEBUG is unset in .env
JWT_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False

# Development specific settings
EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'

# Ensure protected directory exists in development
os.makedirs(PROTECTED_ATTACHMENTS_ROOT, exist_ok=True)
