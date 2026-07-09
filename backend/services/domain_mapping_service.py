"""
Domain Mapping Service
Business logic for domain-to-data-source mappings
"""
from typing import Dict, List, Optional, Any
from sqlalchemy.orm import Session
from crud import domain_mappings, data_sources


def _serialize_domain_mapping(mapping) -> Dict[str, Any]:
    """Serialize a DomainMapping ORM object to a plain dict."""
    return {
        "id": mapping.id,
        "domain": mapping.domain,
        "data_source_name": mapping.data_source_name,
        "default_feature_access": mapping.default_feature_access,
        "created_at": mapping.created_at.isoformat() if mapping.created_at else None,
    }


def list_domain_mappings(db: Session) -> List[Dict[str, Any]]:
    """Return all domain mappings."""
    return [_serialize_domain_mapping(m) for m in domain_mappings.get_all(db)]


def create_domain_mapping(db: Session, data: dict) -> Dict[str, Any]:
    """Create a new domain mapping. Validates data_source_name exists and domain uniqueness."""
    ds = data_sources.get_data_source_by_name(db, data["data_source_name"])
    if not ds:
        raise ValueError(f"Data source '{data['data_source_name']}' does not exist")

    existing = domain_mappings.get_by_domain(db, data["domain"])
    if existing:
        raise ValueError(f"Domain '{data['domain']}' is already mapped")

    mapping = domain_mappings.create(
        db,
        domain=data["domain"],
        data_source_name=data["data_source_name"],
        default_feature_access=data.get("default_feature_access"),
    )
    return _serialize_domain_mapping(mapping)


def update_domain_mapping(
    db: Session, mapping_id: int, data: dict
) -> Optional[Dict[str, Any]]:
    """Update a domain mapping. Validates data_source_name if provided."""
    ds_name = data.get("data_source_name")
    if ds_name is not None:
        ds = data_sources.get_data_source_by_name(db, ds_name)
        if not ds:
            raise ValueError(f"Data source '{ds_name}' does not exist")

    mapping = domain_mappings.update(
        db,
        mapping_id,
        data_source_name=ds_name,
        default_feature_access=data.get("default_feature_access"),
    )
    return _serialize_domain_mapping(mapping) if mapping else None


def delete_domain_mapping(db: Session, mapping_id: int) -> bool:
    """Delete a domain mapping. Returns True if deleted, False if not found."""
    return domain_mappings.delete(db, mapping_id)
