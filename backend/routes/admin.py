"""
Admin Routes
Management endpoints for Data Sources, Organizations, and Users.

Current active endpoints:
  /data-sources  — Create and manage data sources (the primary scoping unit)
  /provision     — Quick-create a data source in one call

Future-use endpoints (kept for when multi-tenancy is activated):
  /organizations — Organization CRUD
  /users         — User CRUD
"""
from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.orm import Session
from typing import List, Optional

from database import get_db
from routes.schemas import (
    OrganizationCreate, OrganizationUpdate, OrganizationResponse,
    UserCreate, UserUpdate, UserResponse,
    DataSourceCreate, DataSourceUpdate, DataSourceResponse,
    ProvisionRequest,
    DomainMappingCreate, DomainMappingUpdate, DomainMappingResponse,
)
from services import organization_service, user_service, data_source_service, domain_mapping_service

router = APIRouter()


# ==================== DATA SOURCES (active) ====================

@router.post("/data-sources", response_model=DataSourceResponse)
def create_data_source(ds_data: DataSourceCreate, db: Session = Depends(get_db)):
    """
    Create a new data source.

    The 'name' field becomes the value used in the Data-Source HTTP header
    for all ICP/lead/analytics API calls. Use a short slug-style name.

    organization_id is optional — can be linked to an org later.
    """
    try:
        return data_source_service.create_data_source(db, ds_data.model_dump())
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/data-sources", response_model=List[DataSourceResponse])
def list_data_sources(
    organization_id: Optional[int] = None,
    db: Session = Depends(get_db)
):
    """
    List data sources.
    Pass ?organization_id=N to filter by org, or omit to get all.
    """
    try:
        return data_source_service.get_data_sources_by_organization(db, organization_id)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/data-sources/{ds_id}", response_model=DataSourceResponse)
def get_data_source(ds_id: int, db: Session = Depends(get_db)):
    """Get data source by ID"""
    try:
        ds = data_source_service.get_data_source_by_id(db, ds_id)
        if not ds:
            raise HTTPException(status_code=404, detail="Data source not found")
        return ds
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.put("/data-sources/{ds_id}", response_model=DataSourceResponse)
def update_data_source(
    ds_id: int, ds_data: DataSourceUpdate, db: Session = Depends(get_db)
):
    """Update data source display_name / description"""
    try:
        ds = data_source_service.update_data_source(db, ds_id, ds_data.model_dump())
        if not ds:
            raise HTTPException(status_code=404, detail="Data source not found")
        return ds
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/data-sources/{ds_id}/geo", response_model=DataSourceResponse)
def clear_data_source_geo(ds_id: int, db: Session = Depends(get_db)):
    """Clear all geo/location fields on a data source (set to NULL).

    Called by the frontend DELETE /api/geo-settings to reset the stadium-distance
    location filter without deleting the data source itself.
    """
    try:
        ds = data_source_service.clear_data_source_geo(db, ds_id)
        if not ds:
            raise HTTPException(status_code=404, detail="Data source not found")
        return ds
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/data-sources/{ds_id}")
def delete_data_source(ds_id: int, db: Session = Depends(get_db)):
    """Delete data source (cascades to buyers, icps, leads)"""
    try:
        if not data_source_service.delete_data_source(db, ds_id):
            raise HTTPException(status_code=404, detail="Data source not found")
        return {"status": "success", "message": "Data source deleted"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ==================== PROVISION (quick setup) ====================

@router.post("/provision")
def provision_data_source(body: ProvisionRequest, db: Session = Depends(get_db)):
    """
    Quick-create a data source in a single call.

    This is the fastest way to get a new data source ready for use.
    After this call, the frontend can immediately use:
        Data-Source: <data_source_name>
    in all API headers.

    Returns the created data source + a ready-to-copy header string.
    """
    try:
        ds = data_source_service.create_data_source(db, {
            "name": body.data_source_name,
            "display_name": body.data_source_display_name,
            "description": body.data_source_description,
        })
        return {
            "status": "success",
            "message": f"Data source '{ds['name']}' created successfully",
            "data_source": ds,
            "api_header": f"Data-Source: {ds['name']}",
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ==================== ORGANIZATIONS (future multi-tenancy) ====================

@router.post("/organizations", response_model=OrganizationResponse,
             summary="[Future] Create organization")
def create_organization(org_data: OrganizationCreate, db: Session = Depends(get_db)):
    """Reserved for future multi-tenancy activation."""
    try:
        return organization_service.create_organization(db, org_data.model_dump())
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/organizations", response_model=List[OrganizationResponse],
            summary="[Future] List organizations")
def list_organizations(db: Session = Depends(get_db)):
    """Reserved for future multi-tenancy activation."""
    try:
        return organization_service.get_all_organizations(db)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/organizations/{org_id}", response_model=OrganizationResponse,
            summary="[Future] Get organization")
def get_organization(org_id: int, db: Session = Depends(get_db)):
    """Reserved for future multi-tenancy activation."""
    try:
        org = organization_service.get_organization_by_id(db, org_id)
        if not org:
            raise HTTPException(status_code=404, detail="Organization not found")
        return org
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.put("/organizations/{org_id}", response_model=OrganizationResponse,
            summary="[Future] Update organization")
def update_organization(
    org_id: int, org_data: OrganizationUpdate, db: Session = Depends(get_db)
):
    """Reserved for future multi-tenancy activation."""
    try:
        org = organization_service.update_organization(db, org_id, org_data.model_dump())
        if not org:
            raise HTTPException(status_code=404, detail="Organization not found")
        return org
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/organizations/{org_id}", summary="[Future] Delete organization")
def delete_organization(org_id: int, db: Session = Depends(get_db)):
    """Reserved for future multi-tenancy activation."""
    try:
        if not organization_service.delete_organization(db, org_id):
            raise HTTPException(status_code=404, detail="Organization not found")
        return {"status": "success", "message": "Organization deleted"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ==================== USERS (future multi-tenancy) ====================

@router.post("/users", response_model=UserResponse,
             summary="[Future] Create user")
def create_user(user_data: UserCreate, db: Session = Depends(get_db)):
    """Reserved for future multi-tenancy activation. Clerk manages users today."""
    try:
        return user_service.create_user(db, user_data.model_dump())
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/users", response_model=List[UserResponse],
            summary="[Future] List users")
def list_users(organization_id: Optional[int] = None, db: Session = Depends(get_db)):
    """Reserved for future multi-tenancy activation. Clerk manages users today."""
    try:
        return user_service.get_users_by_organization(db, organization_id)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/users/{user_id}", response_model=UserResponse,
            summary="[Future] Get user")
def get_user(user_id: int, db: Session = Depends(get_db)):
    """Reserved for future multi-tenancy activation. Clerk manages users today."""
    try:
        user = user_service.get_user_by_id(db, user_id)
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        return user
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.put("/users/{user_id}", response_model=UserResponse,
            summary="[Future] Update user")
def update_user(user_id: int, user_data: UserUpdate, db: Session = Depends(get_db)):
    """Reserved for future multi-tenancy activation. Clerk manages users today."""
    try:
        user = user_service.update_user(db, user_id, user_data.model_dump())
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        return user
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/users/{user_id}", summary="[Future] Delete user")
def delete_user(user_id: int, db: Session = Depends(get_db)):
    """Reserved for future multi-tenancy activation. Clerk manages users today."""
    try:
        if not user_service.delete_user(db, user_id):
            raise HTTPException(status_code=404, detail="User not found")
        return {"status": "success", "message": "User deleted"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ==================== DOMAIN MAPPINGS ====================

@router.get("/domain-mappings", response_model=List[DomainMappingResponse])
def list_domain_mappings(db: Session = Depends(get_db)):
    """List all domain-to-data-source mappings."""
    try:
        return domain_mapping_service.list_domain_mappings(db)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/domain-mappings", response_model=DomainMappingResponse, status_code=201)
def create_domain_mapping(body: DomainMappingCreate, db: Session = Depends(get_db)):
    """Create a new domain mapping."""
    try:
        return domain_mapping_service.create_domain_mapping(db, body.model_dump())
    except ValueError as e:
        msg = str(e)
        if "already mapped" in msg:
            raise HTTPException(status_code=409, detail=msg)
        raise HTTPException(status_code=400, detail=msg)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.put("/domain-mappings/{mapping_id}", response_model=DomainMappingResponse)
def update_domain_mapping(
    mapping_id: int, body: DomainMappingUpdate, db: Session = Depends(get_db)
):
    """Update a domain mapping."""
    try:
        result = domain_mapping_service.update_domain_mapping(db, mapping_id, body.model_dump())
        if not result:
            raise HTTPException(status_code=404, detail="Domain mapping not found")
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/domain-mappings/{mapping_id}")
def delete_domain_mapping(mapping_id: int, db: Session = Depends(get_db)):
    """Delete a domain mapping."""
    try:
        if not domain_mapping_service.delete_domain_mapping(db, mapping_id):
            raise HTTPException(status_code=404, detail="Domain mapping not found")
        return {"success": True}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
