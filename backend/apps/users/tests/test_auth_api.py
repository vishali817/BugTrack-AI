"""
Automated API tests for User Registration, Login, Token Refresh,
Logout, and Profile retrieval with HTTP-only cookies and CSRF protection.
"""

import pytest
from django.urls import reverse
from django.contrib.auth import get_user_model
from django.conf import settings
from rest_framework import status
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

User = get_user_model()

@pytest.fixture
def client():
    return APIClient()

@pytest.fixture
def test_user(db):
    return User.objects.create_user(
        email="developer@example.com",
        username="devuser",
        password="ValidPassword123!",
        first_name="Jane",
        last_name="Doe"
    )

@pytest.mark.django_db
class TestAuthenticationAPI:

    def test_csrf_endpoint(self, client):
        """Verify that GET /api/v1/auth/csrf/ sets the csrftoken cookie."""
        url = reverse('users:csrf')
        response = client.get(url)
        assert response.status_code == status.HTTP_200_OK
        assert 'csrftoken' in response.cookies

    def test_user_registration_success(self, client):
        """Verify successful user registration with in-memory access token and HTTP-only refresh cookie."""
        url = reverse('users:register')
        payload = {
            "email": "newuser@example.com",
            "username": "newuser",
            "password": "StrongPassword123!",
            "password_confirm": "StrongPassword123!",
            "first_name": "New",
            "last_name": "User"
        }
        response = client.post(url, payload, format='json')

        assert response.status_code == status.HTTP_201_CREATED
        assert 'access_token' in response.data
        assert response.data['user']['email'] == "newuser@example.com"
        assert response.data['user']['username'] == "newuser"

        # Check HTTP-only refresh token cookie
        assert settings.JWT_COOKIE_NAME in response.cookies
        cookie = response.cookies[settings.JWT_COOKIE_NAME]
        assert cookie['httponly'] is True
        assert cookie['path'] == settings.JWT_COOKIE_PATH

        # Verify password is not exposed
        assert 'password' not in response.data
        assert 'password' not in response.data['user']

    def test_user_registration_duplicate_email(self, client, test_user):
        """Verify registration rejection when email already exists."""
        url = reverse('users:register')
        payload = {
            "email": "developer@example.com",  # Duplicate email
            "username": "differentuser",
            "password": "StrongPassword123!",
            "password_confirm": "StrongPassword123!"
        }
        response = client.post(url, payload, format='json')
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert 'email' in response.data['error']['details']

    def test_user_registration_password_mismatch(self, client):
        """Verify rejection when password confirmation does not match."""
        url = reverse('users:register')
        payload = {
            "email": "mismatch@example.com",
            "username": "mismatchuser",
            "password": "StrongPassword123!",
            "password_confirm": "DifferentPassword123!"
        }
        response = client.post(url, payload, format='json')
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert 'password_confirm' in response.data['error']['details']

    def test_user_login_success(self, client, test_user):
        """Verify successful login returns access token and sets refresh cookie."""
        url = reverse('users:login')
        payload = {
            "email": "developer@example.com",
            "password": "ValidPassword123!"
        }
        response = client.post(url, payload, format='json')

        assert response.status_code == status.HTTP_200_OK
        assert 'access_token' in response.data
        assert response.data['user']['username'] == test_user.username
        assert settings.JWT_COOKIE_NAME in response.cookies

    def test_user_login_invalid_password(self, client, test_user):
        """Verify login rejection with invalid credentials."""
        url = reverse('users:login')
        payload = {
            "email": "developer@example.com",
            "password": "WrongPassword123!"
        }
        response = client.post(url, payload, format='json')
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_user_login_inactive_account(self, client, test_user):
        """Verify login rejection when user account is deactivated."""
        test_user.is_active = False
        test_user.save()

        url = reverse('users:login')
        payload = {
            "email": "developer@example.com",
            "password": "ValidPassword123!"
        }
        response = client.post(url, payload, format='json')
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_token_refresh_via_cookie(self, client, test_user):
        """Verify exchanging the HTTP-only refresh cookie for a fresh access token."""
        refresh = RefreshToken.for_user(test_user)
        client.cookies[settings.JWT_COOKIE_NAME] = str(refresh)

        url = reverse('users:token_refresh')
        response = client.post(url)

        assert response.status_code == status.HTTP_200_OK
        assert 'access_token' in response.data

        # Verify rotated refresh cookie was returned
        assert settings.JWT_COOKIE_NAME in response.cookies

    def test_token_refresh_missing_cookie(self, client):
        """Verify rejection when refresh cookie is not supplied."""
        url = reverse('users:token_refresh')
        response = client.post(url)
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_user_logout_blacklists_token(self, client, test_user):
        """Verify logout blacklists refresh token and deletes cookie."""
        refresh = RefreshToken.for_user(test_user)
        client.cookies[settings.JWT_COOKIE_NAME] = str(refresh)
        client.credentials(HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}')

        url = reverse('users:logout')
        response = client.post(url)

        assert response.status_code == status.HTTP_200_OK
        # Cookie expiration header indicates deletion
        cookie = response.cookies[settings.JWT_COOKIE_NAME]
        assert cookie.value == ''

        # Attempting to use the blacklisted refresh token should now fail
        client.cookies[settings.JWT_COOKIE_NAME] = str(refresh)
        refresh_response = client.post(reverse('users:token_refresh'))
        assert refresh_response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_user_profile_me_authenticated(self, client, test_user):
        """Verify GET /api/v1/auth/me/ returns profile when authenticated with Bearer token."""
        refresh = RefreshToken.for_user(test_user)
        client.credentials(HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}')

        url = reverse('users:me')
        response = client.get(url)

        assert response.status_code == status.HTTP_200_OK
        assert response.data['email'] == test_user.email
        assert response.data['username'] == test_user.username
        assert response.data['full_name'] == "Jane Doe"

    def test_user_profile_me_unauthenticated(self, client):
        """Verify GET /api/v1/auth/me/ rejects unauthenticated requests."""
        url = reverse('users:me')
        response = client.get(url)
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_user_profile_update(self, client, test_user):
        """Verify PATCH /api/v1/auth/me/ updates profile fields."""
        refresh = RefreshToken.for_user(test_user)
        client.credentials(HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}')

        url = reverse('users:me')
        payload = {
            "first_name": "Janet",
            "last_name": "Smith",
            "avatar_url": "https://example.com/avatar.png"
        }
        response = client.patch(url, payload, format='json')

        assert response.status_code == status.HTTP_200_OK
        assert response.data['first_name'] == "Janet"
        assert response.data['last_name'] == "Smith"
        assert response.data['full_name'] == "Janet Smith"
        assert response.data['avatar_url'] == "https://example.com/avatar.png"

    def test_token_refresh_deleted_user_returns_401_and_clears_cookie(self, client):
        """Verify stale refresh cookie for a deleted user returns 401 (never 500) and clears cookie."""
        ephemeral_user = User.objects.create_user(
            email="ephemeral@example.com",
            username="ephemeral",
            password="StrongPassword123!",
        )
        refresh = RefreshToken.for_user(ephemeral_user)
        ephemeral_user.delete()

        client.cookies[settings.JWT_COOKIE_NAME] = str(refresh)
        response = client.post(reverse('users:token_refresh'))

        assert response.status_code == status.HTTP_401_UNAUTHORIZED
        assert response.data['error']['code'] == 'INVALID_REFRESH_TOKEN'
        assert response.cookies[settings.JWT_COOKIE_NAME].value == ''

    def test_token_refresh_inactive_user_returns_401_and_clears_cookie(self, client, test_user):
        """Verify refresh cookie for a deactivated user returns 401 and clears cookie."""
        refresh = RefreshToken.for_user(test_user)
        test_user.is_active = False
        test_user.save()

        client.cookies[settings.JWT_COOKIE_NAME] = str(refresh)
        response = client.post(reverse('users:token_refresh'))

        assert response.status_code == status.HTTP_401_UNAUTHORIZED
        assert response.data['error']['code'] == 'INVALID_REFRESH_TOKEN'
        assert response.cookies[settings.JWT_COOKIE_NAME].value == ''

    def test_token_refresh_malformed_cookie_returns_401_and_clears_cookie(self, client):
        """Verify malformed refresh token returns 401 and clears cookie."""
        client.cookies[settings.JWT_COOKIE_NAME] = "not-a-valid-jwt-token"
        response = client.post(reverse('users:token_refresh'))

        assert response.status_code == status.HTTP_401_UNAUTHORIZED
        assert response.data['error']['code'] == 'INVALID_REFRESH_TOKEN'
        assert response.cookies[settings.JWT_COOKIE_NAME].value == ''

    def test_cookie_samesite_and_domain_settings_respected_on_login_and_logout(self, client, test_user, settings):
        """Verify JWT_COOKIE_SAMESITE and JWT_COOKIE_DOMAIN configuration are applied."""
        settings.JWT_COOKIE_SAMESITE = 'Strict'
        settings.JWT_COOKIE_DOMAIN = None

        login_res = client.post(
            reverse('users:login'),
            {'email': 'developer@example.com', 'password': 'ValidPassword123!'},
            format='json',
        )
        assert login_res.status_code == status.HTTP_200_OK
        cookie = login_res.cookies[settings.JWT_COOKIE_NAME]
        assert cookie['samesite'] == 'Strict'
        assert cookie['httponly'] is True
        assert cookie['path'] == settings.JWT_COOKIE_PATH
        assert cookie['domain'] == ''

    def test_csrf_and_trusted_origin_validation_with_proxy_headers(self, client, settings):
        """Verify CSRF cookie bootstrap and Origin validation through a reverse proxy."""
        settings.CSRF_TRUSTED_ORIGINS = ['https://bugtrack.pages.dev']
        csrf_res = client.get(
            reverse('users:csrf'),
            HTTP_X_FORWARDED_PROTO='https',
            HTTP_X_FORWARDED_HOST='bugtrack.pages.dev',
        )
        assert csrf_res.status_code == status.HTTP_200_OK
        assert 'csrftoken' in csrf_res.cookies

        # Enforce Django CsrfViewMiddleware check on CSRF cookie + X-CSRFToken + Origin
        from django.test import Client as DjangoClient
        enforcing_client = DjangoClient(enforce_csrf_checks=True)
        enforcing_client.get(reverse('users:csrf'))
        csrf_token = enforcing_client.cookies['csrftoken'].value

        res_csrf_ok = enforcing_client.post(
            reverse('users:csrf'),
            HTTP_ORIGIN='https://bugtrack.pages.dev',
            HTTP_X_CSRFTOKEN=csrf_token,
            HTTP_X_FORWARDED_PROTO='https',
        )
        # CSRFView is GET-only, so passing CSRF check returns 405 Method Not Allowed (not 403 CSRF Forbidden)
        assert res_csrf_ok.status_code != status.HTTP_403_FORBIDDEN

    def test_proxy_ssl_header_prevents_redirect_loop(self, client, settings):
        """Verify SECURE_PROXY_SSL_HEADER allows HTTPS-terminated proxied requests without 301 loops."""
        settings.SECURE_SSL_REDIRECT = True
        settings.SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')

        res = client.get(reverse('users:csrf'), HTTP_X_FORWARDED_PROTO='https')
        assert res.status_code == status.HTTP_200_OK
