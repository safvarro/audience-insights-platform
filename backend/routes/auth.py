"""
Authentication Routes — PyJWT-based

Provides JWT token issuance and refresh for the ICP API.
All protected API routes require:
    Authorization: Bearer <access_token>

Endpoints:
    POST /api/auth/token    — login with username + password → JWT
    POST /api/auth/refresh  — swap a valid token for a fresh one
    GET  /api/auth/me       — verify token and return claims

Config is centralised in core/config.py (env vars read once at startup):
    API_USERNAME, API_PASSWORD, JWT_SECRET_KEY, JWT_ALGORITHM, JWT_EXPIRE_HOURS
"""
import jwt
import logging
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import BaseModel, SecretStr

from core.config import (
    API_USERNAME,
    API_PASSWORD,
    JWT_SECRET_KEY,
    JWT_ALGORITHM,
    JWT_EXPIRE_HOURS,
)
from routes.dependencies import http_bearer

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Auth"])


# ── Helpers ───────────────────────────────────────────────────────────────────

def format_time_remaining(seconds_left: int) -> str:
    """
    Convert remaining seconds → human-readable "X hours Y minutes" string.

    Examples:
        86340  → "23 hours 59 minutes"
        2700   → "0 hours 45 minutes"
        30     → "0 hours 0 minutes"
    """
    if seconds_left <= 0:
        return "0 hours 0 minutes"
    hours   = seconds_left // 3600
    minutes = (seconds_left % 3600) // 60
    return f"{hours} hours {minutes} minutes"


def create_token(subject: str) -> dict:
    """
    Issue a signed HS256 JWT and return the full response payload including
    human-readable expiry info.
    """
    now        = datetime.now(timezone.utc)
    expires_at = now + timedelta(hours=JWT_EXPIRE_HOURS)
    seconds_remaining = int((expires_at - now).total_seconds())

    payload = {
        "sub": subject,
        "iat": now,
        "exp": expires_at,
    }

    token = jwt.encode(payload, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)

    return {
        "access_token": token,
        "token_type":   "Bearer",
        "expires_in":   format_time_remaining(seconds_remaining),
        "expires_at":   expires_at.strftime("%Y-%m-%dT%H:%M:%SZ"),
    }


def decode_token(token: str) -> dict:
    """
    Decode and verify a JWT.
    Raises HTTPException 401 on any failure (expired, malformed, wrong signature).
    """
    try:
        return jwt.decode(token, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token has expired")
    except jwt.InvalidTokenError as exc:
        raise HTTPException(status_code=401, detail=f"Invalid token: {exc}")


# ── Request schema ────────────────────────────────────────────────────────────

class LoginRequest(BaseModel):
    username: str
    # SecretStr so the raw password is never echoed back in Pydantic
    # validation errors (which include the submitted `input` by default)
    # or in any accidental log of the model instance.
    password: SecretStr


# ── Routes ────────────────────────────────────────────────────────────────────

@router.post(
    "/auth/token",
    summary="Login — obtain a JWT access token",
    response_description="Bearer token with human-readable expiry details",
)
def login(body: LoginRequest):
    """
    Authenticate with username + password and receive a signed JWT.

    **Request body:**
    ```json
    { "username": "super_admin", "password": "" }
    ```

    **Response:**
    ```json
    {
      "access_token": "eyJ...",
      "token_type":   "Bearer",
      "expires_in":   "23 hours 59 minutes",
      "expires_at":   "2026-03-20T05:45:00Z"
    }
    ```

    Use the token on all subsequent requests:
    ```
    Authorization: Bearer eyJ...
    ```
    """
    if body.username != API_USERNAME or body.password.get_secret_value() != API_PASSWORD:
        logger.warning(f"Failed login attempt — username='{body.username}'")
        raise HTTPException(status_code=401, detail="Invalid username or password")

    logger.info(f"Login successful — username='{body.username}'")
    return create_token(subject=body.username)


@router.post(
    "/auth/refresh",
    summary="Refresh — swap a valid token for a fresh one",
    response_description="New bearer token with updated expiry countdown",
)
def refresh_token(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(http_bearer),
):
    """
    Exchange a still-valid JWT for a brand-new one with a full expiry window.

    **Header required (use the Authorize button in Swagger UI):**
    ```
    Authorization: Bearer eyJ...
    ```

    Returns a new token where `expires_in` counts from *now*.
    The original token stays valid until its own `exp` — stateless JWT,
    no server-side revocation.
    """
    if not credentials:
        raise HTTPException(status_code=401, detail="Authorization header missing")

    payload = decode_token(credentials.credentials)   # raises 401 if invalid / expired
    subject = payload.get("sub", "unknown")
    logger.info(f"Token refreshed — subject='{subject}'")
    return create_token(subject=subject)


@router.get(
    "/auth/me",
    summary="Verify token and return current user info",
)
def me(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(http_bearer),
):
    """
    Validate the current Bearer token and return the embedded claims
    with a live expiry countdown.

    Useful for frontend health-checks and debugging token state.
    Use the Authorize button in Swagger UI to pre-fill the token.
    """
    if not credentials:
        raise HTTPException(status_code=401, detail="Authorization header missing")

    payload = decode_token(credentials.credentials)

    exp_ts       = payload.get("exp", 0)
    iat_ts       = payload.get("iat", 0)
    now_ts       = int(datetime.now(timezone.utc).timestamp())
    seconds_left = max(0, exp_ts - now_ts)

    return {
        "sub":        payload.get("sub"),
        "issued_at":  datetime.fromtimestamp(iat_ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "expires_at": datetime.fromtimestamp(exp_ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "expires_in": format_time_remaining(seconds_left),
        "valid":      True,
    }
