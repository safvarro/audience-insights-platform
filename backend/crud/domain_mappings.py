"""
DomainMapping CRUD operations
Simple functions for database access
"""
from sqlalchemy.orm import Session
from typing import Optional, List
from database import DomainMapping


def get_all(db: Session) -> List[DomainMapping]:
    """Get all domain mappings."""
    return db.query(DomainMapping).all()


def get_by_id(db: Session, mapping_id: int) -> Optional[DomainMapping]:
    """Get domain mapping by ID."""
    return db.query(DomainMapping).filter(DomainMapping.id == mapping_id).first()


def get_by_domain(db: Session, domain: str) -> Optional[DomainMapping]:
    """Get domain mapping by domain string."""
    return db.query(DomainMapping).filter(DomainMapping.domain == domain).first()


def create(
    db: Session,
    domain: str,
    data_source_name: str,
    default_feature_access: Optional[dict] = None,
) -> DomainMapping:
    """Create a new domain mapping."""
    mapping = DomainMapping(
        domain=domain,
        data_source_name=data_source_name,
        default_feature_access=default_feature_access,
    )
    db.add(mapping)
    db.commit()
    db.refresh(mapping)
    return mapping


def update(
    db: Session,
    mapping_id: int,
    data_source_name: Optional[str] = None,
    default_feature_access: Optional[dict] = None,
) -> Optional[DomainMapping]:
    """Update a domain mapping."""
    mapping = get_by_id(db, mapping_id)
    if not mapping:
        return None

    if data_source_name is not None:
        mapping.data_source_name = data_source_name
    if default_feature_access is not None:
        mapping.default_feature_access = default_feature_access

    db.commit()
    db.refresh(mapping)
    return mapping


def delete(db: Session, mapping_id: int) -> bool:
    """Delete a domain mapping. Returns True if deleted, False if not found."""
    mapping = get_by_id(db, mapping_id)
    if not mapping:
        return False

    db.delete(mapping)
    db.commit()
    return True
