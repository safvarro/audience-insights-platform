"""
Lead CRUD operations
Simple functions for database access (replaces NewLead + ProspectLead CRUD from database_old.py)
Unified table with flexible filtering - supports both uploaded and Audience AI leads
"""
from sqlalchemy.orm import Session
from sqlalchemy import func, or_, text
from typing import List, Optional, Dict, Any
from datetime import datetime
from database import Lead


def create_lead(db: Session, lead_data: Dict[str, Any]) -> Lead:
    """Create a new lead (supports both uploaded and Audience AI sources)"""
    lead = Lead(**lead_data)
    db.add(lead)
    db.commit()
    db.refresh(lead)
    return lead


def bulk_create_leads(db: Session, leads_data: List[Dict[str, Any]]) -> int:
    """Bulk create leads and return count created"""
    lead_objects = [Lead(**data) for data in leads_data]
    db.bulk_save_objects(lead_objects)
    db.commit()
    return len(lead_objects)


def get_lead_by_id(db: Session, lead_id: int) -> Optional[Lead]:
    """Get lead by ID"""
    return db.query(Lead).filter(Lead.id == lead_id).first()


def get_lead_by_person_id(db: Session, data_source_id: int, person_id: str) -> Optional[Lead]:
    """Get lead by person_id"""
    return db.query(Lead).filter(
        Lead.data_source_id == data_source_id,
        Lead.person_id == person_id
    ).first()


def get_lead_by_email(db: Session, data_source_id: int, email: str) -> Optional[Lead]:
    """Get lead by email"""
    return db.query(Lead).filter(
        Lead.data_source_id == data_source_id,
        func.lower(Lead.email) == email.lower()
    ).first()


def get_leads(
    db: Session,
    data_source_id: int,
    category: Optional[str] = None,
    lead_source: Optional[str] = None,  # "uploaded" or "Audience AI"
    persona: Optional[str] = None,
    is_contacted: Optional[bool] = None,
    is_deleted: Optional[bool] = None,
    entity_type: Optional[str] = None,
    pipeline_run_id: Optional[str] = None,
    min_score: Optional[float] = None,
    # ── Location filters (query into JSONB address array) ────────────────
    zip_code: Optional[str] = None,
    cbsa: Optional[int] = None,
    city: Optional[str] = None,
    state: Optional[str] = None,
    county: Optional[str] = None,
    skip: int = 0,
    limit: int = 1000
) -> List[Lead]:
    """
    Get leads with flexible filtering - combine any filters you want!
    
    Examples:
        # Get all uploaded leads for a category
        get_leads(db, ds_id, category="Season Ticket", lead_source="uploaded")
        
        # Get uncontacted Audience AI leads
        get_leads(db, ds_id, lead_source="Audience AI", is_contacted=False, is_deleted=False)
        
        # Get high-scoring leads for a persona
        get_leads(db, ds_id, persona="Premium Buyer", min_score=80.0)
        
        # Filter by location (checks address column, falls back to full_profile->addresses)
        get_leads(db, ds_id, state="TX", city="Brownsville")
        get_leads(db, ds_id, cbsa=15180, limit=500)
    """
    query = db.query(Lead).filter(Lead.data_source_id == data_source_id)
    
    # Apply filters (all optional, combine as needed!)
    if category:
        query = query.filter(func.lower(Lead.category) == category.lower())
    
    if lead_source:
        query = query.filter(Lead.lead_source == lead_source)
    
    if persona:
        query = query.filter(func.lower(Lead.persona) == persona.lower())
    
    if is_contacted is not None:
        query = query.filter(Lead.is_contacted == is_contacted)
    
    # Default: exclude deleted leads unless explicitly requested
    if is_deleted is None:
        query = query.filter(Lead.is_deleted == False)
    else:
        query = query.filter(Lead.is_deleted == is_deleted)
    
    if entity_type:
        query = query.filter(Lead.entity_type == entity_type)

    if pipeline_run_id:
        query = query.filter(Lead.pipeline_run_id == pipeline_run_id)
    
    if min_score is not None:
        query = query.filter(Lead.best_segment_score >= min_score)

    # ── Location filters ─────────────────────────────────────────────────
    # Uses EXISTS subqueries with jsonb_array_elements to avoid the
    # PostgreSQL restriction that set-returning functions are not allowed
    # in WHERE clauses. Falls back to full_profile->'addresses' for leads
    # stored before the address extraction fix (where address column was empty).
    if city:
        city_lower = city.lower()
        query = query.filter(or_(
            text(
                "EXISTS (SELECT 1 FROM jsonb_array_elements(leads.address) AS a"
                " WHERE lower(a->>'city') = :city_lower)"
            ).bindparams(city_lower=city_lower),
            text(
                "EXISTS (SELECT 1 FROM jsonb_array_elements(leads.full_profile->'addresses') AS a"
                " WHERE lower(a->>'city') = :city_lower)"
            ).bindparams(city_lower=city_lower),
        ))

    if state:
        state_lower = state.lower()
        query = query.filter(or_(
            text(
                "EXISTS (SELECT 1 FROM jsonb_array_elements(leads.address) AS a"
                " WHERE lower(a->>'state') = :state_lower)"
            ).bindparams(state_lower=state_lower),
            text(
                "EXISTS (SELECT 1 FROM jsonb_array_elements(leads.full_profile->'addresses') AS a"
                " WHERE lower(a->>'state') = :state_lower)"
            ).bindparams(state_lower=state_lower),
        ))

    if county:
        county_lower = county.lower()
        query = query.filter(or_(
            text(
                "EXISTS (SELECT 1 FROM jsonb_array_elements(leads.address) AS a"
                " WHERE lower(a->>'county_name') = :county_lower)"
            ).bindparams(county_lower=county_lower),
            text(
                "EXISTS (SELECT 1 FROM jsonb_array_elements(leads.full_profile->'addresses') AS a"
                " WHERE lower(a->>'county_name') = :county_lower)"
            ).bindparams(county_lower=county_lower),
        ))

    if cbsa is not None:
        query = query.filter(or_(
            Lead.address.contains([{"cbsa": cbsa}]),
            Lead.full_profile["addresses"].contains([{"cbsa": cbsa}])
        ))
    if zip_code:
        query = query.filter(or_(
            Lead.address.contains([{"zip": zip_code}]),
            Lead.full_profile["addresses"].contains([{"zip": zip_code}])
        ))
    
    return query.order_by(Lead.created_at.desc()).offset(skip).limit(limit).all()


def get_lead_count(
    db: Session,
    data_source_id: int,
    category: Optional[str] = None,
    lead_source: Optional[str] = None,
    is_contacted: Optional[bool] = None,
    is_deleted: Optional[bool] = None
) -> int:
    """Get count of leads with optional filters"""
    query = db.query(Lead).filter(Lead.data_source_id == data_source_id)
    
    if category:
        query = query.filter(func.lower(Lead.category) == category.lower())
    
    if lead_source:
        query = query.filter(Lead.lead_source == lead_source)
    
    if is_contacted is not None:
        query = query.filter(Lead.is_contacted == is_contacted)
    
    # Default: exclude deleted leads unless explicitly requested
    if is_deleted is None:
        query = query.filter(Lead.is_deleted == False)
    else:
        query = query.filter(Lead.is_deleted == is_deleted)
    
    return query.count()


def get_lead_count_by_category(
    db: Session,
    data_source_id: int,
    lead_source: Optional[str] = None,
    is_deleted: bool = False
) -> Dict[str, int]:
    """Get count of leads per category"""
    query = db.query(
        Lead.category,
        func.count(Lead.id).label('count')
    ).filter(
        Lead.data_source_id == data_source_id,
        Lead.is_deleted == is_deleted
    )
    
    if lead_source:
        query = query.filter(Lead.lead_source == lead_source)
    
    results = query.group_by(Lead.category).all()
    
    return {category: count for category, count in results if category}


def update_lead(
    db: Session,
    lead_id: int,
    **kwargs
) -> Optional[Lead]:
    """Update lead fields"""
    lead = get_lead_by_id(db, lead_id)
    if not lead:
        return None
    
    for key, value in kwargs.items():
        if hasattr(lead, key):
            setattr(lead, key, value)
    
    lead.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(lead)
    return lead


def update_lead_status(
    db: Session,
    lead_id: int,
    is_contacted: Optional[bool] = None,
    is_deleted: Optional[bool] = None
) -> Optional[Lead]:
    """Update lead tracking fields (contacted/deleted status)"""
    lead = get_lead_by_id(db, lead_id)
    if not lead:
        return None
    
    if is_contacted is not None:
        lead.is_contacted = is_contacted
    
    if is_deleted is not None:
        lead.is_deleted = is_deleted
    
    lead.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(lead)
    return lead


def bulk_update_leads_status(
    db: Session,
    lead_ids: List[int],
    is_contacted: Optional[bool] = None,
    is_deleted: Optional[bool] = None
) -> int:
    """
    Bulk update lead status for multiple leads.
    Returns count of leads updated.
    """
    if not lead_ids:
        return 0
    
    update_values = {}
    if is_contacted is not None:
        update_values["is_contacted"] = is_contacted
    if is_deleted is not None:
        update_values["is_deleted"] = is_deleted
    
    if not update_values:
        return 0
    
    # Add updated_at
    update_values["updated_at"] = datetime.utcnow()
    
    # Perform bulk update
    count = db.query(Lead).filter(Lead.id.in_(lead_ids)).update(
        update_values,
        synchronize_session=False
    )
    db.commit()
    
    return count


def delete_lead(db: Session, lead_id: int) -> bool:
    """Permanently delete a lead"""
    lead = get_lead_by_id(db, lead_id)
    if not lead:
        return False
    
    db.delete(lead)
    db.commit()
    return True


def delete_leads_by_data_source(db: Session, data_source_id: int) -> int:
    """Delete all leads for a data source (returns count deleted)"""
    count = db.query(Lead).filter(Lead.data_source_id == data_source_id).delete()
    db.commit()
    return count
