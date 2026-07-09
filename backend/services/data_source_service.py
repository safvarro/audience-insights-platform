"""
Data Source Service
Business logic for data source management

All function names here must match what routes/admin.py calls exactly.
Crud calls use keyword args that match crud/data_sources.py signatures.
"""
from typing import Dict, List, Optional, Any
from sqlalchemy.orm import Session
from crud import data_sources


# ── Private helpers ──────────────────────────────────────────────────────────

def _serialize_data_source(ds) -> Dict[str, Any]:
    """Serialize a DataSource ORM object to a plain dict."""
    return {
        "id": ds.id,
        "organization_id": ds.organization_id,
        "name": ds.name,
        "display_name": ds.display_name,
        "description": ds.description,
        "total_buyers": ds.total_buyers or 0,
        "total_revenue": float(ds.total_revenue) if ds.total_revenue else 0.0,
        "last_pipeline_run_at": (
            ds.last_pipeline_run_at.isoformat() if ds.last_pipeline_run_at else None
        ),
        "created_at": ds.created_at.isoformat() if ds.created_at else None,
        # Geo / stadium-distance fields
        "geo_address": ds.geo_address,
        "geo_latitude": ds.geo_latitude,
        "geo_longitude": ds.geo_longitude,
        "geo_radius_miles": ds.geo_radius_miles,
    }


# ── Public API (names must match routes/admin.py calls) ──────────────────────

def create_data_source(db: Session, data: dict) -> Dict[str, Any]:
    """
    Create a new data source.

    Args:
        db:   Database session
        data: Dict with keys:
                name             (required — slug-style, e.g. "zoom-info")
                display_name     (optional — auto-fills from name if omitted)
                description      (optional)
                organization_id  (optional — can be linked to an org later)

    Returns:
        Serialized data source dict
    """
    ds = data_sources.create_data_source(
        db,
        name=data["name"],
        display_name=data.get("display_name") or data["name"],
        description=data.get("description"),
        organization_id=data.get("organization_id"),   # optional
    )
    return _serialize_data_source(ds)


def get_data_source_by_id(db: Session, ds_id: int) -> Optional[Dict[str, Any]]:
    """Get data source by internal ID. Returns None if not found."""
    ds = data_sources.get_data_source_by_id(db, ds_id)
    return _serialize_data_source(ds) if ds else None


def get_data_source_by_name(db: Session, name: str) -> Optional[Dict[str, Any]]:
    """
    Get data source by its slug-style name (e.g. 'zoom-info').
    Used by routes to resolve the Data-Source header to a full object.
    """
    ds = data_sources.get_data_source_by_name(db, name)
    return _serialize_data_source(ds) if ds else None


def get_data_sources_by_organization(
    db: Session, organization_id: int
) -> List[Dict[str, Any]]:
    """Return all data sources belonging to an organization."""
    ds_list = data_sources.get_data_sources_by_org(db, org_id=organization_id)
    return [_serialize_data_source(ds) for ds in ds_list]


def update_data_source(db: Session, ds_id: int, data: dict) -> Optional[Dict[str, Any]]:
    """
    Update a data source's mutable fields (display_name, description, geo settings).

    Args:
        db:    Database session
        ds_id: Data source ID
        data:  Dict with optional keys: display_name, description,
               geo_address, geo_latitude, geo_longitude, geo_radius_miles

    Returns:
        Updated data source dict, or None if not found
    """
    ds = data_sources.update_data_source(
        db,
        ds_id,
        display_name=data.get("display_name"),
        description=data.get("description"),
        geo_address=data.get("geo_address"),
        geo_latitude=data.get("geo_latitude"),
        geo_longitude=data.get("geo_longitude"),
        geo_radius_miles=data.get("geo_radius_miles"),
    )
    return _serialize_data_source(ds) if ds else None


def clear_data_source_geo(db: Session, ds_id: int) -> Optional[Dict[str, Any]]:
    """
    Clear all geo/location fields on a data source (set to NULL).

    Returns:
        Updated data source dict, or None if not found
    """
    ds = data_sources.clear_data_source_geo(db, ds_id)
    return _serialize_data_source(ds) if ds else None


def delete_data_source(db: Session, ds_id: int) -> bool:
    """
    Delete a data source (cascades to buyers, icps, leads).

    Returns:
        True if deleted, False if not found
    """
    return data_sources.delete_data_source(db, ds_id)
