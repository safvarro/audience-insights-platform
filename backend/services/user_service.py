"""
User Service
Business logic for user management

All function names here must match what routes/admin.py calls exactly.
Field names use the DB model names: clerk_user_id, name (not clerk_id / first_name / last_name).
"""
from typing import Dict, List, Optional, Any
from sqlalchemy.orm import Session
from crud import users


# ── Private helpers ──────────────────────────────────────────────────────────

def _serialize_user(user) -> Dict[str, Any]:
    """Serialize a User ORM object to a plain dict."""
    return {
        "id": user.id,
        "organization_id": user.organization_id,
        "clerk_user_id": user.clerk_user_id,    # ← DB field name (not "clerk_id")
        "email": user.email,
        "name": user.name,                       # ← single field (not first_name/last_name)
        "role": user.role,
        "is_active": user.is_active,
        "created_at": user.created_at.isoformat() if user.created_at else None,
    }


# ── Public API (names must match routes/admin.py calls) ──────────────────────

def create_user(db: Session, data: dict) -> Dict[str, Any]:
    """
    Create a new user.

    Args:
        db:   Database session
        data: Dict with keys:
                organization_id (required)
                clerk_user_id   (required)
                email           (required)
                name            (optional)
                role            (optional, default "user")

    Returns:
        Serialized user dict
    """
    user = users.create_user(
        db,
        organization_id=data["organization_id"],
        clerk_user_id=data["clerk_user_id"],
        email=data["email"],
        name=data.get("name"),
        role=data.get("role", "user"),
    )
    return _serialize_user(user)


def get_user_by_id(db: Session, user_id: int) -> Optional[Dict[str, Any]]:
    """Get user by internal ID. Returns None if not found."""
    user = users.get_user_by_id(db, user_id)
    return _serialize_user(user) if user else None


def get_user_by_clerk_id(db: Session, clerk_user_id: str) -> Optional[Dict[str, Any]]:
    """
    Get user by Clerk authentication ID.
    This is the primary lookup used by POST /api/auth/me after Clerk login.
    """
    user = users.get_user_by_clerk_id(db, clerk_user_id)
    return _serialize_user(user) if user else None


def get_users_by_organization(db: Session, organization_id: int) -> List[Dict[str, Any]]:
    """Return all users belonging to an organization."""
    user_list = users.get_users_by_organization(db, org_id=organization_id)
    return [_serialize_user(u) for u in user_list]


def update_user(db: Session, user_id: int, data: dict) -> Optional[Dict[str, Any]]:
    """
    Update a user's mutable fields (name, role, is_active).

    Args:
        db:      Database session
        user_id: User ID
        data:    Dict with optional keys: name, role, is_active

    Returns:
        Updated user dict, or None if not found
    """
    user = users.update_user(
        db,
        user_id,
        name=data.get("name"),
        role=data.get("role"),
        is_active=data.get("is_active"),
    )
    return _serialize_user(user) if user else None


def delete_user(db: Session, user_id: int) -> bool:
    """
    Permanently delete a user.

    Returns:
        True if deleted, False if not found
    """
    return users.delete_user(db, user_id)
