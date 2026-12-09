"""
Authentication and User Profile Views for BugTrack AI.
Enforces in-memory access tokens, HTTP-only refresh cookies, CSRF protection,
and token blacklisting on logout.
"""

from django.conf import settings
from django.contrib.auth import get_user_model
from django.views.decorators.csrf import ensure_csrf_cookie
from django.utils.decorators import method_decorator
from rest_framework import status, permissions
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.exceptions import TokenError, InvalidToken
from rest_framework_simplejwt.serializers import TokenRefreshSerializer

User = get_user_model()

from apps.users.serializers import (
    UserRegistrationSerializer,
    UserLoginSerializer,
    UserProfileSerializer,
    UserProfileUpdateSerializer
)

def set_refresh_cookie(response: Response, refresh_token: str) -> None:
    """Helper to attach the refresh token as a secure, HTTP-only cookie."""
    cookie_kwargs = {
        'key': settings.JWT_COOKIE_NAME,
        'value': str(refresh_token),
        'max_age': int(settings.REFRESH_TOKEN_LIFETIME.total_seconds()),
        'httponly': settings.JWT_COOKIE_HTTPONLY,
        'secure': settings.JWT_COOKIE_SECURE,
        'samesite': settings.JWT_COOKIE_SAMESITE,
        'path': settings.JWT_COOKIE_PATH,
    }
    if getattr(settings, 'JWT_COOKIE_DOMAIN', None):
        cookie_kwargs['domain'] = settings.JWT_COOKIE_DOMAIN
    response.set_cookie(**cookie_kwargs)

def clear_refresh_cookie(response: Response) -> None:
    """Helper to delete the refresh token cookie."""
    delete_kwargs = {
        'key': settings.JWT_COOKIE_NAME,
        'path': settings.JWT_COOKIE_PATH,
        'samesite': settings.JWT_COOKIE_SAMESITE,
    }
    if getattr(settings, 'JWT_COOKIE_DOMAIN', None):
        delete_kwargs['domain'] = settings.JWT_COOKIE_DOMAIN
    response.delete_cookie(**delete_kwargs)

@method_decorator(ensure_csrf_cookie, name='dispatch')
class CSRFTokenView(APIView):
    """
    Public endpoint to establish the standard Django 'csrftoken' cookie
    required for mutating authentication requests from the SPA client.
    """
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        return Response({'detail': 'CSRF cookie set successfully.'}, status=status.HTTP_200_OK)

class UserRegistrationView(APIView):
    """
    Public endpoint to register a new user account.
    Returns in-memory access token in JSON body and sets refresh token in HTTP-only cookie.
    """
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = UserRegistrationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()

        # Generate JWT token pair
        refresh = RefreshToken.for_user(user)

        response = Response({
            'user': UserProfileSerializer(user).data,
            'access_token': str(refresh.access_token)
        }, status=status.HTTP_201_CREATED)

        set_refresh_cookie(response, str(refresh))
        return response

class UserLoginView(APIView):
    """
    Public endpoint to authenticate with email and password.
    Returns in-memory access token in JSON body and sets refresh token in HTTP-only cookie.
    """
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = UserLoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data['user']

        refresh = RefreshToken.for_user(user)

        response = Response({
            'user': UserProfileSerializer(user).data,
            'access_token': str(refresh.access_token)
        }, status=status.HTTP_200_OK)

        set_refresh_cookie(response, str(refresh))
        return response

class CookieTokenRefreshView(APIView):
    """
    Exchanges an HTTP-only refresh cookie for a fresh access token.
    Rotates the refresh token and updates the cookie if token rotation is enabled.
    """
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        raw_refresh = request.COOKIES.get(settings.JWT_COOKIE_NAME) or request.data.get('refresh')
        if not raw_refresh:
            return Response(
                {'error': {'code': 'MISSING_REFRESH_TOKEN', 'message': 'Refresh token cookie is missing.'}},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            refresh_serializer = TokenRefreshSerializer(data={'refresh': raw_refresh})
            refresh_serializer.is_valid(raise_exception=True)
        except (TokenError, InvalidToken, AuthenticationFailed, User.DoesNotExist):
            response = Response(
                {
                    'error': {
                        'code': 'INVALID_REFRESH_TOKEN',
                        'message': 'Refresh token is invalid, expired, or account is no longer active.',
                    }
                },
                status=status.HTTP_401_UNAUTHORIZED
            )
            clear_refresh_cookie(response)
            return response

        data = refresh_serializer.validated_data
        response = Response({
            'access_token': data['access']
        }, status=status.HTTP_200_OK)

        # If a rotated refresh token was generated, update the cookie
        if 'refresh' in data:
            set_refresh_cookie(response, data['refresh'])

        return response

class UserLogoutView(APIView):
    """
    Logs out the authenticated user by blacklisting the active refresh token
    and clearing the HTTP-only refresh cookie.
    """
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        raw_refresh = request.COOKIES.get(settings.JWT_COOKIE_NAME) or request.data.get('refresh')
        if raw_refresh:
            try:
                token = RefreshToken(raw_refresh)
                token.blacklist()
            except (TokenError, InvalidToken):
                # Token may have already expired or been rotated; proceed with cookie deletion
                pass

        response = Response({'detail': 'Logged out successfully.'}, status=status.HTTP_200_OK)
        clear_refresh_cookie(response)
        return response

class UserProfileView(APIView):
    """
    Protected endpoint to retrieve and update the authenticated user's profile.
    """
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        serializer = UserProfileSerializer(request.user)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def patch(self, request):
        serializer = UserProfileUpdateSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(UserProfileSerializer(request.user).data, status=status.HTTP_200_OK)
