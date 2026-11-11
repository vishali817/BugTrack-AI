"""
Root URL router for BugTrack AI API.
All API endpoints are versioned under /api/v1/.
"""

from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path('admin/', admin.site.urls),
    # Version 1 API routes
    path('api/v1/auth/', include('apps.users.urls')),
    path('api/v1/projects/', include('apps.projects.urls')),
    path('api/v1/', include('apps.issues.urls')),
    path('api/v1/', include('apps.analytics.urls')),
    path('api/v1/ai/', include('apps.ai_assistant.urls')),
    path('api/v1/', include('apps.github_sync.urls')),
]
