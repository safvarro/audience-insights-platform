"""
API Schemas
Pydantic models for API request/response validation

Field names here must match the database models in database.py exactly.

Note on Organization & User schemas:
    These schemas exist for future use when multi-tenancy is activated.
    Currently Clerk manages organizations and users on the frontend.
    The CRUD endpoints in admin.py are available but not required for day-to-day use.
"""
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from datetime import datetime


# ==================== ICP Schemas ====================

class CategoryData(BaseModel):
    """Audience category data with purchase counts and revenue"""
    name: str
    purchases: int
    revenue: int


# ==================== Lead Schemas ====================

class BulkLeadUpdate(BaseModel):
    """Request model for bulk lead updates"""
    prospect_ids: List[int]
    is_contacted: Optional[bool] = None
    is_deleted: Optional[bool] = None


class GenerateLeadsRequest(BaseModel):
    """Request model for generating new leads"""
    persona: Optional[Dict[str, Any]] = None
    category: str
    persona_name: str
    limit: Optional[int] = 100
    data_source: Optional[str] = "zoom-info"


# ==================== Organization Schemas (future use) ====================

class OrganizationCreate(BaseModel):
    """
    Request model for creating an organization.
    Reserved for future multi-tenancy activation.
    slug is auto-generated from name if not provided.
    """
    name: str
    slug: Optional[str] = None
    description: Optional[str] = None


class OrganizationUpdate(BaseModel):
    """Request model for updating an organization"""
    name: Optional[str] = None
    slug: Optional[str] = None
    description: Optional[str] = None


class OrganizationResponse(BaseModel):
    """Response model for organization data"""
    id: int
    name: str
    slug: str
    description: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


# ==================== User Schemas (future use) ====================

class UserCreate(BaseModel):
    """
    Request model for creating a user.
    Reserved for future multi-tenancy activation — Clerk manages users today.

    All fields except email are optional to allow flexible creation.
    """
    email: str
    name: Optional[str] = None
    role: str = "user"
    organization_id: Optional[int] = None      # optional — Clerk manages org membership
    clerk_user_id: Optional[str] = None        # optional — only needed for backend lookups


class UserUpdate(BaseModel):
    """Request model for updating a user"""
    name: Optional[str] = None
    role: Optional[str] = None
    is_active: Optional[bool] = None


class UserResponse(BaseModel):
    """Response model for user data"""
    id: int
    email: str
    name: Optional[str] = None
    role: str
    is_active: bool
    organization_id: Optional[int] = None
    clerk_user_id: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


# ==================== Data Source Schemas ====================

class DataSourceCreate(BaseModel):
    """
    Request model for creating a data source.

    organization_id is OPTIONAL — a data source can exist standalone
    without an org until multi-tenancy is activated.
    """
    name: str                                  # slug-style: "zoom-info", "indy-11"
    display_name: Optional[str] = None         # human-readable label (auto-fills from name)
    description: Optional[str] = None
    organization_id: Optional[int] = None      # optional org link


class DataSourceUpdate(BaseModel):
    """Request model for updating a data source"""
    display_name: Optional[str] = None
    description: Optional[str] = None
    # Geo / stadium-distance fields
    geo_address: Optional[str] = None
    geo_latitude: Optional[float] = None
    geo_longitude: Optional[float] = None
    geo_radius_miles: Optional[float] = None


class DataSourceResponse(BaseModel):
    """Response model for data source data"""
    id: int
    name: str
    display_name: Optional[str] = None
    description: Optional[str] = None
    organization_id: Optional[int] = None
    total_buyers: Optional[int] = 0
    total_revenue: Optional[float] = 0.0
    last_pipeline_run_at: Optional[datetime] = None
    created_at: datetime
    # Geo / stadium-distance fields
    geo_address: Optional[str] = None
    geo_latitude: Optional[float] = None
    geo_longitude: Optional[float] = None
    geo_radius_miles: Optional[float] = None

    class Config:
        from_attributes = True


# ==================== Provision Schema ====================

class ProvisionRequest(BaseModel):
    """
    Request model for POST /api/admin/provision.

    Minimum required: just a data source name.
    Organization linking is optional — can be added later when multi-tenancy is activated.
    """
    data_source_name: str                           # required — slug: "zoom-info"
    data_source_display_name: Optional[str] = None
    data_source_description: Optional[str] = None


# ==================== Domain Mapping Schemas ====================

class DomainMappingCreate(BaseModel):
    domain: str
    data_source_name: str
    default_feature_access: Optional[Dict[str, Any]] = None


class DomainMappingUpdate(BaseModel):
    data_source_name: Optional[str] = None
    default_feature_access: Optional[Dict[str, Any]] = None


class DomainMappingResponse(BaseModel):
    id: int
    domain: str
    data_source_name: str
    default_feature_access: Optional[Dict[str, Any]] = None
    created_at: datetime

    class Config:
        from_attributes = True


# ==================== Chat Session Schemas ====================

class RenameSessionRequest(BaseModel):
    """Request model for renaming a chat session."""
    clerk_user_id: str
    title: str


# ==================== Trait Search Lead Discovery Schemas ====================

class DiscoverLeadsRequest(BaseModel):
    """Request model for natural-language lead discovery.

    Uses trait_search → entity_find → entity_enrich to discover new leads
    from a plain English query (e.g. "people interested in soccer and live events").
    """
    query: str                                       # Natural language audience description
    limit: int = 100                                 # Max leads to generate (1-15000)
    top_n_traits: int = 10                           # Traits to use from trait_search (1-100)
    category: str                                    # Category label for saved leads
    domains: Optional[List[str]] = None              # Optional trait domain filter


