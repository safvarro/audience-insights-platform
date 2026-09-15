"""
DataSource CRUD operations
Simple functions for database access
"""
from sqlalchemy.orm import Session
from typing import Optional, List
from datetime import datetime
from database import DataSource


def create_data_source(
    db: Session,
    name: str,
    display_name: Optional[str] = None,
    description: Optional[str] = None,
    organization_id: Optional[int] = None,   # nullable — org is optional until multi-tenancy is needed
) -> DataSource:
    """Create a new data source (organization is optional)"""
    ds = DataSource(
        organization_id=organization_id,
        name=name,
        display_name=display_name or name,
        description=description
    )
    db.add(ds)
    db.commit()
    db.refresh(ds)
    return ds


def get_data_source_by_id(db: Session, ds_id: int) -> Optional[DataSource]:
    """Get data source by ID"""
    return db.query(DataSource).filter(DataSource.id == ds_id).first()


def get_data_source_by_name(db: Session, name: str) -> Optional[DataSource]:
    """Get data source by unique name"""
    return db.query(DataSource).filter(DataSource.name == name).first()


def get_data_source_id_by_name(db: Session, name: str) -> Optional[int]:
    """
    Get data_source_id from name (e.g., 'zoom-info' → 1)
    This is a helper for service layer to convert string names to IDs
    """
    ds = get_data_source_by_name(db, name)
    return ds.id if ds else None


def get_data_sources_by_org(
    db: Session,
    org_id: Optional[int],
    skip: int = 0,
    limit: int = 100
) -> List[DataSource]:
    """
    Get data sources filtered by org.
    If org_id is None, returns ALL data sources (useful when no org system is active).
    """
    if org_id is None:
        return get_all_data_sources(db, skip=skip, limit=limit)
    return db.query(DataSource).filter(
        DataSource.organization_id == org_id
    ).offset(skip).limit(limit).all()


def get_all_data_sources(db: Session, skip: int = 0, limit: int = 100) -> List[DataSource]:
    """Get all data sources across all organizations"""
    return db.query(DataSource).offset(skip).limit(limit).all()


def update_data_source(
    db: Session,
    ds_id: int,
    display_name: Optional[str] = None,
    description: Optional[str] = None,
    geo_address: Optional[str] = None,
    geo_latitude: Optional[float] = None,
    geo_longitude: Optional[float] = None,
    geo_radius_miles: Optional[float] = None,
) -> Optional[DataSource]:
    """Update data source fields (display_name, description, and geo settings)"""
    ds = get_data_source_by_id(db, ds_id)
    if not ds:
        return None

    if display_name is not None:
        ds.display_name = display_name
    if description is not None:
        ds.description = description
    if geo_address is not None:
        ds.geo_address = geo_address
    if geo_latitude is not None:
        ds.geo_latitude = geo_latitude
    if geo_longitude is not None:
        ds.geo_longitude = geo_longitude
    if geo_radius_miles is not None:
        ds.geo_radius_miles = geo_radius_miles

    ds.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(ds)
    return ds


def clear_data_source_geo(db: Session, ds_id: int) -> Optional[DataSource]:
    """Clear all geo/location fields on a data source (set to NULL)."""
    ds = get_data_source_by_id(db, ds_id)
    if not ds:
        return None

    ds.geo_address = None
    ds.geo_latitude = None
    ds.geo_longitude = None
    ds.geo_radius_miles = None
    ds.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(ds)
    return ds


def update_data_source_metrics(
    db: Session,
    ds_id: int,
    total_buyers: Optional[int] = None,
    total_revenue: Optional[float] = None,
    last_pipeline_run_at: Optional[datetime] = None
) -> Optional[DataSource]:
    """Update data source metadata/statistics"""
    ds = get_data_source_by_id(db, ds_id)
    if not ds:
        return None
    
    if total_buyers is not None:
        ds.total_buyers = total_buyers
    if total_revenue is not None:
        ds.total_revenue = total_revenue
    if last_pipeline_run_at is not None:
        ds.last_pipeline_run_at = last_pipeline_run_at
    
    ds.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(ds)
    return ds


def delete_data_source(db: Session, ds_id: int) -> bool:
    """Delete data source (cascades to buyers, icps, leads)"""
    ds = get_data_source_by_id(db, ds_id)
    if not ds:
        return False
    
    db.delete(ds)
    db.commit()
    return True


def get_data_source_count_by_org(db: Session, org_id: int) -> int:
    """Get number of data sources for an organization"""
    return db.query(DataSource).filter(
        DataSource.organization_id == org_id
    ).count()
