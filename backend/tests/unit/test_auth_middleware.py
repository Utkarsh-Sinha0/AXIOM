"""
Unit Tests for Authentication Middleware
Sprint 6: Testing & Quality Assurance

Test coverage for JWT authentication and authorization.
"""

import json
import pytest
from unittest.mock import AsyncMock, patch
from datetime import datetime, timedelta
from uuid import uuid4

from fastapi import HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from app.middleware.auth import AuthMiddleware, JWTAuth
from app.infrastructure.database.models.users import User


class TestJWTAuth:
    """Test JWT authentication functionality."""

    @pytest.fixture
    def jwt_auth(self):
        """Create JWTAuth instance."""
        return JWTAuth(secret_key="test_secret", algorithm="HS256")

    @pytest.fixture
    def sample_user(self):
        """Sample user for testing."""
        return User(
            id=uuid4(),
            email="test@example.com",
            full_name="Test User",
            role="analyst",
            is_active=True
        )

    def test_create_access_token_success(self, jwt_auth, sample_user):
        """Test successful access token creation."""
        token = jwt_auth.create_access_token(
            user_id=str(sample_user.id),
            email=sample_user.email,
            role=sample_user.role
        )
        
        assert token is not None
        assert isinstance(token, str)
        assert len(token.split('.')) == 3  # JWT has 3 parts

    def test_create_access_token_with_expiry(self, jwt_auth, sample_user):
        """Test access token creation with custom expiry."""
        expires_delta = timedelta(hours=2)
        token = jwt_auth.create_access_token(
            user_id=str(sample_user.id),
            email=sample_user.email,
            role=sample_user.role,
            expires_delta=expires_delta
        )
        
        assert token is not None
        assert isinstance(token, str)

    def test_verify_token_success(self, jwt_auth, sample_user):
        """Test successful token verification."""
        token = jwt_auth.create_access_token(
            user_id=str(sample_user.id),
            email=sample_user.email,
            role=sample_user.role
        )
        
        payload = jwt_auth.verify_token(token)
        
        assert payload is not None
        assert payload["user_id"] == str(sample_user.id)
        assert payload["email"] == sample_user.email
        assert payload["role"] == sample_user.role

    def test_verify_token_invalid(self, jwt_auth):
        """Test token verification with invalid token."""
        invalid_token = "invalid.token.here"
        
        with pytest.raises(HTTPException) as exc_info:
            jwt_auth.verify_token(invalid_token)
        
        assert exc_info.value.status_code == status.HTTP_401_UNAUTHORIZED
        assert "Invalid token" in str(exc_info.value.detail)

    def test_verify_token_expired(self, jwt_auth, sample_user):
        """Test token verification with expired token."""
        # Create token with very short expiry
        expires_delta = timedelta(seconds=-1)  # Already expired
        token = jwt_auth.create_access_token(
            user_id=str(sample_user.id),
            email=sample_user.email,
            role=sample_user.role,
            expires_delta=expires_delta
        )
        
        with pytest.raises(HTTPException) as exc_info:
            jwt_auth.verify_token(token)
        
        assert exc_info.value.status_code == status.HTTP_401_UNAUTHORIZED
        assert "Token expired" in str(exc_info.value.detail)

    def test_refresh_token_success(self, jwt_auth, sample_user):
        """Test successful token refresh."""
        token = jwt_auth.create_access_token(
            user_id=str(sample_user.id),
            email=sample_user.email,
            role=sample_user.role
        )
        
        new_token = jwt_auth.refresh_token(token)
        
        assert new_token is not None
        assert isinstance(new_token, str)
        assert new_token != token  # Should be different token

    def test_refresh_token_invalid(self, jwt_auth):
        """Test token refresh with invalid token."""
        invalid_token = "invalid.token.here"
        
        with pytest.raises(HTTPException) as exc_info:
            jwt_auth.refresh_token(invalid_token)
        
        assert exc_info.value.status_code == status.HTTP_401_UNAUTHORIZED

    def test_hash_password_success(self, jwt_auth):
        """Test successful password hashing."""
        password = "test_password_123"
        hashed = jwt_auth.hash_password(password)
        
        assert hashed is not None
        assert isinstance(hashed, str)
        assert hashed != password
        assert len(hashed) > 50  # bcrypt hashes are long

    def test_verify_password_success(self, jwt_auth):
        """Test successful password verification."""
        password = "test_password_123"
        hashed = jwt_auth.hash_password(password)
        
        assert jwt_auth.verify_password(password, hashed) is True

    def test_verify_password_failure(self, jwt_auth):
        """Test password verification failure."""
        password = "test_password_123"
        wrong_password = "wrong_password"
        hashed = jwt_auth.hash_password(password)
        
        assert jwt_auth.verify_password(wrong_password, hashed) is False

    def test_create_user_session(self, jwt_auth, sample_user):
        """Test user session creation."""
        session_data = jwt_auth.create_user_session(sample_user)
        
        assert session_data is not None
        assert "access_token" in session_data
        assert "token_type" in session_data
        assert "expires_in" in session_data
        assert session_data["token_type"] == "bearer"


class TestAuthMiddleware:
    """Test authentication middleware."""

    @pytest.fixture
    def mock_session(self):
        """Mock database session."""
        return AsyncMock()

    @pytest.fixture
    def auth_middleware(self, mock_session):
        """Create AuthMiddleware instance."""
        return AuthMiddleware(mock_session)

    @pytest.fixture
    def sample_user(self):
        """Sample user for testing."""
        return User(
            id=uuid4(),
            email="test@example.com",
            password_hash="$2b$12$hashed_password_here",
            full_name="Test User",
            role="analyst",
            is_active=True
        )

    @pytest.mark.asyncio
    async def test_authenticate_success(self, auth_middleware, mock_session, sample_user):
        """Test successful authentication."""
        credentials = HTTPAuthorizationCredentials(
            scheme="bearer",
            credentials="valid_token_here"
        )
        
        # Mock user lookup
        mock_session.get.return_value = sample_user
        
        with patch.object(auth_middleware.jwt_auth, 'verify_token', return_value={
            "user_id": str(sample_user.id),
            "email": sample_user.email,
            "role": sample_user.role
        }):
            user = await auth_middleware.authenticate(credentials)
        
        assert user is not None
        assert user.id == sample_user.id
        assert user.email == sample_user.email

    @pytest.mark.asyncio
    async def test_authenticate_invalid_token(self, auth_middleware):
        """Test authentication with invalid token."""
        credentials = HTTPAuthorizationCredentials(
            scheme="bearer",
            credentials="invalid_token"
        )
        
        with patch.object(auth_middleware.jwt_auth, 'verify_token', 
                         side_effect=HTTPException(status_code=401, detail="Invalid token")):
            with pytest.raises(HTTPException) as exc_info:
                await auth_middleware.authenticate(credentials)
        
        assert exc_info.value.status_code == 401

    @pytest.mark.asyncio
    async def test_authenticate_user_not_found(self, auth_middleware, mock_session):
        """Test authentication with non-existent user."""
        credentials = HTTPAuthorizationCredentials(
            scheme="bearer",
            credentials="valid_token"
        )
        
        user_id = uuid4()
        mock_session.get.return_value = None
        
        with patch.object(auth_middleware.jwt_auth, 'verify_token', return_value={
            "user_id": str(user_id),
            "email": "test@example.com",
            "role": "analyst"
        }):
            with pytest.raises(HTTPException) as exc_info:
                await auth_middleware.authenticate(credentials)
        
        assert exc_info.value.status_code == 401
        assert "User not found" in str(exc_info.value.detail)

    @pytest.mark.asyncio
    async def test_authenticate_inactive_user(self, auth_middleware, mock_session):
        """Test authentication with inactive user."""
        inactive_user = User(
            id=uuid4(),
            email="inactive@example.com",
            password_hash="$2b$12$hashed_password_here",
            full_name="Inactive User",
            role="analyst",
            is_active=False
        )
        
        credentials = HTTPAuthorizationCredentials(
            scheme="bearer",
            credentials="valid_token"
        )
        
        mock_session.get.return_value = inactive_user
        
        with patch.object(auth_middleware.jwt_auth, 'verify_token', return_value={
            "user_id": str(inactive_user.id),
            "email": inactive_user.email,
            "role": inactive_user.role
        }):
            with pytest.raises(HTTPException) as exc_info:
                await auth_middleware.authenticate(credentials)
        
        assert exc_info.value.status_code == 401
        assert "User is inactive" in str(exc_info.value.detail)

    @pytest.mark.asyncio
    async def test_authorize_success(self, auth_middleware, sample_user):
        """Test successful authorization."""
        # Test analyst can access analyst resources
        assert await auth_middleware.authorize(sample_user, "analyst") is True
        
        # Test admin can access admin resources
        admin_user = User(
            id=uuid4(),
            email="admin@example.com",
            role="admin",
            is_active=True
        )
        assert await auth_middleware.authorize(admin_user, "admin") is True
        assert await auth_middleware.authorize(admin_user, "analyst") is True  # Admin can access all

    @pytest.mark.asyncio
    async def test_authorize_failure(self, auth_middleware, sample_user):
        """Test authorization failure."""
        # Test analyst cannot access admin resources
        with pytest.raises(HTTPException) as exc_info:
            await auth_middleware.authorize(sample_user, "admin")
        
        assert exc_info.value.status_code == 403
        assert "Insufficient permissions" in str(exc_info.value.detail)

    @pytest.mark.asyncio
    async def test_get_current_user_success(self, auth_middleware, mock_session, sample_user):
        """Test getting current user from token."""
        token = "valid_token"
        
        mock_session.get.return_value = sample_user
        
        with patch.object(auth_middleware.jwt_auth, 'verify_token', return_value={
            "user_id": str(sample_user.id),
            "email": sample_user.email,
            "role": sample_user.role
        }):
            user = await auth_middleware.get_current_user(token)
        
        assert user is not None
        assert user.id == sample_user.id

    @pytest.mark.asyncio
    async def test_get_current_user_invalid_token(self, auth_middleware):
        """Test getting current user with invalid token."""
        token = "invalid_token"
        
        with patch.object(auth_middleware.jwt_auth, 'verify_token', 
                         side_effect=HTTPException(status_code=401, detail="Invalid token")):
            with pytest.raises(HTTPException):
                await auth_middleware.get_current_user(token)

    def test_get_http_bearer_success(self, auth_middleware):
        """Test HTTP Bearer token extraction."""
        auth_header = "Bearer valid_token_here"
        token = auth_middleware.get_http_bearer(auth_header)
        
        assert token == "valid_token_here"

    def test_get_http_bearer_invalid_format(self, auth_middleware):
        """Test HTTP Bearer token extraction with invalid format."""
        auth_header = "InvalidFormat token_here"
        
        with pytest.raises(HTTPException) as exc_info:
            auth_middleware.get_http_bearer(auth_header)
        
        assert exc_info.value.status_code == 401
        assert "Invalid authentication header" in str(exc_info.value.detail)

    def test_get_http_bearer_missing_token(self, auth_middleware):
        """Test HTTP Bearer token extraction with missing token."""
        auth_header = "Bearer"
        
        with pytest.raises(HTTPException) as exc_info:
            auth_middleware.get_http_bearer(auth_header)
        
        assert exc_info.value.status_code == 401
        assert "Token missing" in str(exc_info.value.detail)

    @pytest.mark.asyncio
    async def test_login_success(self, auth_middleware, mock_session, sample_user):
        """Test successful user login."""
        login_data = {
            "email": "test@example.com",
            "password": "test_password_123"
        }
        
        mock_session.get.return_value = sample_user
        
        with patch.object(auth_middleware.jwt_auth, 'verify_password', return_value=True):
            result = await auth_middleware.login(login_data["email"], login_data["password"])
        
        assert result is not None
        assert "access_token" in result
        assert "token_type" in result
        assert result["token_type"] == "bearer"

    @pytest.mark.asyncio
    async def test_login_invalid_credentials(self, auth_middleware, mock_session, sample_user):
        """Test login with invalid credentials."""
        login_data = {
            "email": "test@example.com",
            "password": "wrong_password"
        }
        
        mock_session.get.return_value = sample_user
        
        with patch.object(auth_middleware.jwt_auth, 'verify_password', return_value=False):
            with pytest.raises(HTTPException) as exc_info:
                await auth_middleware.login(login_data["email"], login_data["password"])
        
        assert exc_info.value.status_code == 401
        assert "Invalid credentials" in str(exc_info.value.detail)

    @pytest.mark.asyncio
    async def test_login_user_not_found(self, auth_middleware, mock_session):
        """Test login with non-existent user."""
        login_data = {
            "email": "nonexistent@example.com",
            "password": "test_password"
        }
        
        mock_session.get.return_value = None
        
        with pytest.raises(HTTPException) as exc_info:
            await auth_middleware.login(login_data["email"], login_data["password"])
        
        assert exc_info.value.status_code == 401
        assert "Invalid credentials" in str(exc_info.value.detail)

    @pytest.mark.asyncio
    async def test_logout_success(self, auth_middleware):
        """Test successful logout."""
        token = "valid_token"
        
        # In a real implementation, this might add token to blacklist
        result = await auth_middleware.logout(token)
        
        assert result is True

    @pytest.mark.asyncio
    async def test_validate_token_payload(self, auth_middleware):
        """Test token payload validation."""
        valid_payload = {
            "user_id": str(uuid4()),
            "email": "test@example.com",
            "role": "analyst"
        }
        
        assert auth_middleware.validate_token_payload(valid_payload) is True

    @pytest.mark.asyncio
    async def test_validate_token_payload_missing_fields(self, auth_middleware):
        """Test token payload validation with missing fields."""
        invalid_payload = {
            "user_id": str(uuid4()),
            "email": "test@example.com"
            # Missing "role"
        }
        
        assert auth_middleware.validate_token_payload(invalid_payload) is False
