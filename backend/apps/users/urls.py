"""
URL routes for Authentication and User management in BugTrack AI.
Endpoints are prefixed with /api/v1/auth/.
"""

from django.urls import path
from apps.users.views import (
    CSRFTokenView,
    UserRegistrationView,
    UserLoginView,
    CookieTokenRefreshView,
    UserLogoutView,
    UserProfileView,
)

app_name = 'users'

urlpatterns = [
    path('csrf/', CSRFTokenView.as_view(), name='csrf'),
    path('register/', UserRegistrationView.as_view(), name='register'),
    path('login/', UserLoginView.as_view(), name='login'),
    path('refresh/', CookieTokenRefreshView.as_view(), name='token_refresh'),
    path('logout/', UserLogoutView.as_view(), name='logout'),
    path('me/', UserProfileView.as_view(), name='me'),
]
