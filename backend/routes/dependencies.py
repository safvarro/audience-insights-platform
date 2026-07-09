"""
Route Dependencies
Shared FastAPI dependencies used across routes
"""
import jwt
import logging
from fastapi import Depends, Header, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from typing import Optional

from core.config import JWT_SECRET_KEY, JWT_ALGORITHM, SKIP_AUTH

logger = logging.getLogger(__name__)


# auto_error=False so SKIP_AUTH bypass works without raising on missing header.
http_bearer = HTTPBearer(auto_error=False)


# ── JWT Auth Dependency ───────────────────────────────────────────────────────

def verify_jwt_token(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(http_bearer)
) -> dict:
    """
    FastAPI dependency — validates the JWT Bearer token on every protected request.

    SKIP_AUTH=true: local dev bypass, no token required
    SKIP_AUTH=false: staging + production, Bearer token required on every request

    In Swagger UI: click the Authorize button (top-right), paste your token,
    and it will be sent automatically on all endpoint requests.

    Usage (applied at router level in main.py — no changes needed per-route):
        app.include_router(router, dependencies=[Depends(verify_jwt_token)])

    Raises:
        401 — missing token (when SKIP_AUTH=false)
        401 — expired token
        401 — invalid signature or token format

    Returns:
        dict — decoded JWT payload (contains 'sub', 'iat', 'exp')
    """
    # Local dev bypass — SKIP_AUTH=true in .env skips token validation entirely
    if SKIP_AUTH:
        return {"sub": "dev-user", "skip_auth": True}

    if not credentials:
        raise HTTPException(
            status_code=401,
            detail="Request Unauthorized"
        )

    token = credentials.credentials  # raw token (HTTPBearer strips "Bearer " prefix)

    try:
        payload = jwt.decode(token, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM])
        return payload
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token has expired — please login again via POST /api/auth/token")
    except jwt.InvalidTokenError as exc:
        logger.warning(f"JWT validation failed: {exc}")
        raise HTTPException(status_code=401, detail=f"Invalid token: {exc}")


# ── Data-Source Header Dependencies ──────────────────────────────────────────

def get_data_source_header(data_source: Optional[str] = Header(None)) -> str:
    """
    Dependency to extract Data-Source header with backwards-compatible default.

    If Data-Source header is not provided, returns a 400 error.
    """
    if not data_source or not data_source.strip():
        raise HTTPException(
            status_code=400,
            detail="Data-Source header is required"
        )
    return data_source.strip()

