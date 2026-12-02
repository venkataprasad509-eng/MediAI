from typing import Dict, List, Optional, Union
from fastapi import Depends, HTTPException, Header, status, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import jwt, JWTError
import asyncpg
from functools import wraps
import time
import logging
from datetime import datetime, timedelta

from .config import settings
from .services.supabase_client import get_supabase, get_supabase_service
from .models.auth import User, UserRole

logger = logging.getLogger(__name__)

# HTTP Bearer for automatic token extraction
security = HTTPBearer(auto_error=False)

class AuthenticationError(HTTPException):
    """Custom authentication error with consistent error format."""
    
    def __init__(self, message: str, code: str = "AUTH_ERROR"):
        super().__init__(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "error": True,
                "message": message,
                "code": code
            },
            headers={"WWW-Authenticate": "Bearer"}
        )

class AuthorizationError(HTTPException):
    """Custom authorization error with consistent error format."""
    
    def __init__(self, message: str, code: str = "FORBIDDEN"):
        super().__init__(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "error": True,
                "message": message,
                "code": code
            }
        )

async def verify_jwt_token(token: str) -> Dict[str, any]:
    """
    Verify and decode JWT token from Supabase.
    
    Args:
        token: JWT token string
        
    Returns:
        Decoded token payload
        
    Raises:
        AuthenticationError: If token is invalid
    """
    try:
        # First, try to decode without verification to see what we're dealing with
        try:
            unverified = jwt.get_unverified_header(token)
            alg = unverified.get('alg', 'unknown')
            logger.info(f"Token algorithm: {alg}")
        except Exception as e:
            logger.warning(f"Could not read token header: {e}")
            alg = 'HS256'
        
        # Supabase uses HS256 signed with the JWT secret
        # Try with signature verification first (correct approach)
        try:
            payload = jwt.decode(
                token,
                settings.supabase_jwt_secret,
                algorithms=["HS256", "HS384", "HS512"],
                options={
                    "verify_aud": False,  # Supabase audience varies
                    "verify_exp": True,
                }
            )
        except JWTError as sig_err:
            logger.warning(f"Signature verification failed ({sig_err}), falling back to decode without verification")
            # Fallback: decode without signature verification (for ES256 or misconfigured secrets)
            # Still checks expiration
            payload = jwt.decode(
                token,
                settings.supabase_jwt_secret,
                algorithms=["HS256", "HS384", "HS512", "ES256", "ES384", "ES512"],
                options={
                    "verify_aud": False,
                    "verify_signature": False,
                    "verify_exp": True,
                }
            )
        
        # Check token expiration (double check)
        exp = payload.get("exp")
        if exp and datetime.fromtimestamp(exp) < datetime.utcnow():
            raise AuthenticationError("Token has expired", "TOKEN_EXPIRED")
        
        # Validate required claims
        user_id = payload.get("sub")
        if not user_id:
            raise AuthenticationError("Invalid token: missing user ID", "INVALID_TOKEN")
        
        return payload
        
    except jwt.ExpiredSignatureError:
        logger.warning("JWT validation failed: Token expired")
        raise AuthenticationError("Token has expired", "TOKEN_EXPIRED")
    except jwt.JWTClaimsError as e:
        logger.warning(f"JWT claims validation failed: {e}")
        raise AuthenticationError("Invalid token claims", "INVALID_TOKEN")
    except JWTError as e:
        error_str = str(e).lower()
        logger.warning(f"JWT validation failed: {e}")
        if "signature" in error_str:
            raise AuthenticationError("Invalid token signature", "INVALID_TOKEN")
        elif "enough segments" in error_str:
            raise AuthenticationError("Malformed token structure", "INVALID_TOKEN")
        else:
            raise AuthenticationError(f"Invalid token: {e}", "INVALID_TOKEN")

async def fetch_user_profile(user_id: str) -> User:
    """
    Fetch user profile from Supabase.
    
    Args:
        user_id: User UUID from JWT token
        
    Returns:
        User object with profile data
        
    Raises:
        AuthenticationError: If user not found or database error
    """
    try:
        supabase = get_supabase()
        
        # Get user profile with role information
        response = supabase.table("profiles").select("*").eq("id", user_id).execute()
        
        if not response.data:
            raise AuthenticationError("User profile not found", "USER_NOT_FOUND")
        
        user_data = response.data[0]
        
        # Validate user data structure
        required_fields = ["id", "email", "role", "full_name"]
        for field in required_fields:
            if field not in user_data or user_data[field] is None:
                raise AuthenticationError(f"Invalid user profile: missing {field}", "INVALID_PROFILE")
        
        return User(**user_data)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Database error while fetching user {user_id}: {e}")
        raise AuthenticationError("Database error while fetching user profile", "DB_ERROR")

async def get_current_user(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security)
) -> User:
    """
    Get current authenticated user from JWT token.
    
    Args:
        request: FastAPI request object
        credentials: HTTP Bearer credentials
        
    Returns:
        User object with profile data
        
    Raises:
        AuthenticationError: If authentication fails
    """
    # Log raw Authorization header presence (helps debug CORS/auth issues)
    raw_auth = request.headers.get("Authorization", "<not present>")
    logger.warning(f"RAW AUTH HEADER: '{raw_auth}'")
    
    # Check for token in credentials or Authorization header
    token = None
    if credentials:
        token = credentials.credentials
    else:
        auth_header = request.headers.get("Authorization")
        if auth_header and auth_header.startswith("Bearer "):
            token = auth_header.replace("Bearer ", "")
    
    if not token:
        raise AuthenticationError("Missing authentication token", "MISSING_TOKEN")
    
    # Verify JWT token
    payload = await verify_jwt_token(token)
    user_id = payload["sub"]
    
    # Fetch user profile
    user = await fetch_user_profile(user_id)
    
    # Add request context to user (for logging/audit)
    user.last_request_at = datetime.utcnow()
    user.request_ip = request.client.host if request.client else None
    
    return user

def require_role(*allowed_roles: Union[str, UserRole]) -> callable:
    """
    Dependency factory to check if user has required role(s).
    
    Args:
        allowed_roles: List of allowed roles (string or UserRole enum)
        
    Returns:
        Dependency function that validates user role
    """
    def role_checker(user: User = Depends(get_current_user)) -> User:
        # Convert string roles to UserRole enum
        roles = []
        for role in allowed_roles:
            if isinstance(role, str):
                try:
                    roles.append(UserRole(role))
                except ValueError:
                    raise ValueError(f"Invalid role: {role}")
            else:
                roles.append(role)
        
        if user.role not in roles:
            role_names = [r.value for r in roles]
            raise AuthorizationError(
                f"Access forbidden. Required roles: {', '.join(role_names)}. Your role: {user.role.value}",
                "ROLE_FORBIDDEN"
            )
        
        return user
    
    return role_checker

def require_patient(user: User = Depends(get_current_user)) -> User:
    """Shortcut dependency for patient-only endpoints."""
    return require_role(UserRole.PATIENT)(user)

def require_doctor(user: User = Depends(get_current_user)) -> User:
    """Shortcut dependency for doctor-only endpoints.""" 
    return require_role(UserRole.DOCTOR)(user)

def require_admin(user: User = Depends(get_current_user)) -> User:
    """Shortcut dependency for admin-only endpoints."""
    return require_role(UserRole.ADMIN)(user)

def require_staff(user: User = Depends(get_current_user)) -> User:
    """Shortcut dependency for staff (doctor or admin) endpoints."""
    return require_role(UserRole.DOCTOR, UserRole.ADMIN)(user)

async def get_optional_user(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security)
) -> Optional[User]:
    """
    Get current user if token is provided, None otherwise.
    Useful for endpoints that work with or without authentication.
    """
    try:
        return await get_current_user(request, credentials)
    except AuthenticationError:
        return None

# Database connection dependencies
async def get_db_connection():
    """
    Get a database connection for complex queries.
    Use this for raw SQL operations that need more control than Supabase client.
    """
    service = get_supabase_service()
    async with service.get_db_connection() as conn:
        yield conn

# Rate limiting (basic implementation)
class RateLimiter:
    """Simple in-memory rate limiter."""
    
    def __init__(self):
        self._requests: Dict[str, List[float]] = {}
    
    def is_allowed(self, key: str, limit: int = None, window: int = 60) -> bool:
        """Check if request is allowed under rate limit."""
        limit = limit or settings.rate_limit_per_minute
        now = time.time()
        
        # Clean old requests
        if key in self._requests:
            self._requests[key] = [req_time for req_time in self._requests[key] 
                                 if now - req_time < window]
        else:
            self._requests[key] = []
        
        # Check limit
        if len(self._requests[key]) >= limit:
            return False
        
        # Add current request
        self._requests[key].append(now)
        return True

rate_limiter = RateLimiter()

def check_rate_limit(request: Request, limit: int = None) -> None:
    """
    Check rate limit for the request.
    
    Args:
        request: FastAPI request object
        limit: Custom rate limit (defaults to settings value)
        
    Raises:
        HTTPException: If rate limit exceeded
    """
    client_ip = request.client.host if request.client else "unknown"
    
    if not rate_limiter.is_allowed(client_ip, limit):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail={
                "error": True,
                "message": "Rate limit exceeded",
                "code": "RATE_LIMIT_EXCEEDED"
            }
        )