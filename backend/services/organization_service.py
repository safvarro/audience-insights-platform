"""
Organization Service
Business logic for organization management

All function names here must match what routes/admin.py calls exactly.
Crud calls use positional/keyword args that match crud/organizations.py signatures.
"""
import re
from typing import Dict, List, Optional, Any
from sqlalchemy.orm import Session
from crud import organizations


# ── Private helpers ──────────────────────────────────────────────────────────

def _slugify(name: str) -> str:
    """Convert an org name to a URL-safe slug.  e.g. 'Indy Eleven' → 'indy-eleven'"""
    slug = name.lower().strip()
    slug = re.sub(r'[^a-z0-9]+', '-', slug)
    return slug.strip('-')


def _serialize_organization(org) -> Dict[str, Any]:
    """Serialize an Organization ORM object to a plain dict."""
    return {
        "id": org.id,
        "name": org.name,
        "slug": org.slug,
        "description": org.description,
        "created_at": org.created_at.isoformat() if org.created_at else None,
    }


# ── Public API (names must match routes/admin.py calls) ──────────────────────

def create_organization(db: Session, data: dict) -> Dict[str, Any]:
    """
    Create a new organization.

    Args:
        db:   Database session
        data: Dict with keys: name (required), slug (optional), description (optional)

    Returns:
        Serialized organization dict
    """
    name = data["name"]
    slug = data.get("slug") or _slugify(name)
    description = data.get("description")

    org = organizations.create_organization(db, name=name, slug=slug, description=description)
    return _serialize_organization(org)


def get_organization_by_id(db: Session, org_id: int) -> Optional[Dict[str, Any]]:
    """Get organization by ID. Returns None if not found."""
    org = organizations.get_organization_by_id(db, org_id)
    return _serialize_organization(org) if org else None


def get_all_organizations(db: Session) -> List[Dict[str, Any]]:
    """Return all organizations."""
    return [_serialize_organization(org) for org in organizations.get_all_organizations(db)]


def update_organization(db: Session, org_id: int, data: dict) -> Optional[Dict[str, Any]]:
    """
    Update an organization.

    Args:
        db:     Database session
        org_id: Organization ID
        data:   Dict with optional keys: name, slug, description

    Returns:
        Updated org dict, or None if not found
    """
    name = data.get("name")
    slug = data.get("slug") or (_slugify(name) if name else None)
    description = data.get("description")

    org = organizations.update_organization(
        db, org_id, name=name, slug=slug, description=description
    )
    return _serialize_organization(org) if org else None


def delete_organization(db: Session, org_id: int) -> bool:
    """
    Delete an organization (cascades to users and data sources).

    Returns:
        True if deleted, False if not found
    """
    return organizations.delete_organization(db, org_id)
