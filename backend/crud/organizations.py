"""
Organization CRUD operations
Simple functions for database access
"""
from sqlalchemy.orm import Session
from typing import Optional, List
from datetime import datetime
from database import Organization


def create_organization(
    db: Session,
    name: str,
    slug: str,
    description: Optional[str] = None
) -> Organization:
    """Create a new organization"""
    org = Organization(name=name, slug=slug, description=description)
    db.add(org)
    db.commit()
    db.refresh(org)
    return org


def get_organization_by_id(db: Session, org_id: int) -> Optional[Organization]:
    """Get organization by ID"""
    return db.query(Organization).filter(Organization.id == org_id).first()


def get_organization_by_slug(db: Session, slug: str) -> Optional[Organization]:
    """Get organization by slug"""
    return db.query(Organization).filter(Organization.slug == slug).first()


def get_organization_by_name(db: Session, name: str) -> Optional[Organization]:
    """Get organization by name"""
    return db.query(Organization).filter(Organization.name == name).first()


def get_all_organizations(db: Session, skip: int = 0, limit: int = 100) -> List[Organization]:
    """Get all organizations with pagination"""
    return db.query(Organization).offset(skip).limit(limit).all()


def update_organization(
    db: Session,
    org_id: int,
    name: Optional[str] = None,
    slug: Optional[str] = None,
    description: Optional[str] = None
) -> Optional[Organization]:
    """Update organization fields"""
    org = get_organization_by_id(db, org_id)
    if not org:
        return None
    
    if name is not None:
        org.name = name
    if slug is not None:
        org.slug = slug
    if description is not None:
        org.description = description
    
    org.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(org)
    return org


def delete_organization(db: Session, org_id: int) -> bool:
    """Delete organization (cascades to users and data sources)"""
    org = get_organization_by_id(db, org_id)
    if not org:
        return False
    
    db.delete(org)
    db.commit()
    return True


def get_organization_count(db: Session) -> int:
    """Get total number of organizations"""
    return db.query(Organization).count()
