"""
Development settings for BugTrack AI.
"""

from .base import *

DEBUG = True

# Development specific settings
EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'

# Ensure protected directory exists in development
os.makedirs(PROTECTED_ATTACHMENTS_ROOT, exist_ok=True)
