"""
New Database Schema for ICP Platform
Clean database models for icp_dev database
"""
from sqlalchemy import create_engine, Column, Integer, String, Boolean, Text, DateTime, Float, UniqueConstraint, Index, ForeignKey, Numeric
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session, relationship
from sqlalchemy.dialects.postgresql import JSONB
from datetime import datetime
from typing import Optional, List, Dict, Any
import os

from dotenv import load_dotenv
load_dotenv()
# New Database URL for icp-dev
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://dev:1234@localhost:5432/icp-dev")

# Create engine and session
engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


# ===========================
# ORGANIZATION & USER MANAGEMENT
# ===========================

class Organization(Base):
    """
    Organizations — reserved for future multi-tenancy use.
    Currently Clerk manages organizations on the frontend.
    This table exists so we can link data sources to orgs when needed.
    """
    __tablename__ = "organizations"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(255), unique=True, nullable=False, index=True)
    slug = Column(String(255), unique=True, nullable=False, index=True)
    description = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    users = relationship("User", back_populates="organization")
    data_sources = relationship("DataSource", back_populates="organization")


class User(Base):
    """
    Users — reserved for future use.
    Clerk currently manages all user authentication and org membership on the frontend.
    This table exists so we can store backend-side user metadata if needed later.
    All foreign keys and Clerk IDs are nullable — nothing requires this table today.
    """
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    # nullable=True — org link is optional; Clerk manages org membership
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="SET NULL"), nullable=True, index=True)
    # nullable=True — Clerk ID is stored here only if needed for future DB-side lookups
    clerk_user_id = Column(String(255), unique=True, nullable=True, index=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    name = Column(String(255))
    role = Column(String(50), default="user", nullable=False)  # "user", "admin", "owner"
    is_active = Column(Boolean, default=True, nullable=False)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    organization = relationship("Organization", back_populates="users")


class DataSource(Base):
    """
    Data sources — the primary scoping unit for all ICP/lead/buyer data.

    organization_id is OPTIONAL (nullable). A data source can exist standalone
    without being linked to an org. When the org/user system is activated in
    the future, this FK will be used to enforce multi-tenancy.
    The 'name' column (e.g. 'zoom-info') is the value sent in the
    Data-Source HTTP header and is globally unique on its own.
    """
    __tablename__ = "data_sources"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    # nullable=True — org link is optional until multi-tenancy is activated
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="SET NULL"), nullable=True, index=True)
    
    # Identity
    name = Column(String(255), unique=True, nullable=False, index=True)  # "zoom-info", "indy-11"
    display_name = Column(String(255))
    description = Column(Text)
    
    # Metadata (updated after each pipeline run)
    total_buyers = Column(Integer, default=0)
    total_revenue = Column(Numeric(15, 2), default=0)
    last_pipeline_run_at = Column(DateTime)
    
    # Geo config for audience generation (entity_find location filter)
    # Geocoded at save time via geocode_location MCP tool.
    # If NULL, entity_find runs expression-only (no location filter).
    geo_address = Column(String(500), nullable=True)
    geo_latitude = Column(Float, nullable=True)
    geo_longitude = Column(Float, nullable=True)
    geo_radius_miles = Column(Float, nullable=True)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    organization = relationship("Organization", back_populates="data_sources")
    buyers = relationship("Buyer", back_populates="data_source", cascade="all, delete-orphan")
    icps = relationship("ICPTemplate", back_populates="data_source", cascade="all, delete-orphan")
    leads = relationship("Lead", back_populates="data_source", cascade="all, delete-orphan")
    domain_mappings = relationship("DomainMapping", back_populates="data_source")
    # Note: no UniqueConstraint on (organization_id, name) because org_id is nullable.
    # The unique=True on 'name' alone is sufficient for now.


# ===========================
# BUYER TABLE (RENAMED FROM zoom_info_data)
# ===========================

class Buyer(Base):
    """Purchase history and buyer data - scoped by data_source"""
    __tablename__ = "buyers"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    data_source_id = Column(Integer, ForeignKey("data_sources.id", ondelete="CASCADE"), nullable=False, index=True)
    
    # CSV/Original columns
    product = Column(String(500))
    
    # Company info
    company_name = Column(String(500), index=True)
    employees = Column(Integer)
    sic_codes = Column(Text)
    linkedin_company_url = Column(Text)
    website = Column(String(500))
    
    # Contact info
    last_name = Column(String(255))
    first_name = Column(String(255))
    job_title = Column(String(255))
    linkedin_contact_url = Column(Text)
    person_street = Column(String(500))
    
    # Contact methods
    direct_phone = Column(String(50))
    email_address = Column(String(255), index=True)
    mobile_phone = Column(String(50))
    resolved_email = Column(String(255))
    
    dropdown = Column(String(255))
    lead_source = Column(String(500))  # How the buyer was acquired (from CSV "source" columns)
    
    # Enriched columns
    person_id = Column(String(255), index=True)
    is_resolved = Column(Boolean, nullable=False, default=False, index=True)
    quality_score = Column(Float)
    resolution_source = Column(String(100))
    
    # Derived fields
    category = Column(String(255), index=True)
    revenue = Column(Integer)
    date_purchased = Column(DateTime, index=True)
    
    # Enrichment data (legacy - single blob containing all domains)
    enrichment_data = Column(JSONB)
    
    # Individual enrichment domain columns (from V2 resolve_and_enrich_rows)
    # Each stores the parsed JSON for that domain from the enriched CSV
    address_data = Column(JSONB)      # List of addresses with lat/lon, city, state, zip
    affinity_data = Column(JSONB)     # Brand and category affinities
    content_data = Column(JSONB)      # Content consumption patterns (reads_*, subscribes_*)
    demographic_data = Column(JSONB)  # Age/generation, gender, education, ethnicity, etc.
    email_enrichment_data = Column(JSONB)   # List of enriched email addresses (multiple per person)
    employment_data = Column(JSONB)   # Job/career/occupation info
    financial_data = Column(JSONB)    # Income, credit, donations, investments
    household_data = Column(JSONB)    # Household composition, children, net worth
    id_enrichment_data = Column(JSONB)      # Identity information
    intent_data = Column(JSONB)       # Intent categories and topics
    interest_data = Column(JSONB)     # Interests and hobbies (interested_*)
    lifestyle_data = Column(JSONB)    # Lifestyle choices (pet owner, traveler, etc.)
    maid_data = Column(JSONB)         # Mobile advertising IDs (IDFA/AAID)
    name_data = Column(JSONB)         # Person names (list of first/last combos)
    phone_enrichment_data = Column(JSONB)   # List of enriched phone numbers (multiple per person)
    political_data = Column(JSONB)    # Political affiliation and donations
    purchase_enrichment_data = Column(JSONB) # Purchase history/behavior patterns
    
    # Persona assignment (from V2 pipeline persona-to-lead scoring)
    persona = Column(String(255), index=True)           # Primary (best-scoring) persona name
    persona_score = Column(Float)                        # Primary persona match score (0.0-1.0)
    persona_scores = Column(JSONB)                       # All persona scores: {"Persona A": 0.72, ...}
    persona_list = Column(JSONB)                         # Qualifying personas: ["Persona A", "Persona B"]
    
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    data_source = relationship("DataSource", back_populates="buyers")
    
    __table_args__ = (
        Index('idx_buyer_person_category', 'person_id', 'category'),
        Index('idx_buyer_datasource_category', 'data_source_id', 'category'),
    )


# ===========================
# ICP TEMPLATE TABLE
# ===========================

class ICPTemplate(Base):
    """ICP templates generated from pipeline - scoped by data_source"""
    __tablename__ = "icp_template"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    data_source_id = Column(Integer, ForeignKey("data_sources.id", ondelete="CASCADE"), nullable=False, index=True)
    
    category = Column(String(255), nullable=False, index=True)
    workflow_id = Column(String(255))
    csv_key = Column(String(500))
    
    # Versioning - pipeline_run_id allows tracking multiple runs
    pipeline_run_id = Column(String(64), nullable=False, default="legacy", index=True)
    
    # Source tracking — how the personas were created
    # Values: "pipeline_run" (CSV upload → analyze_customers) | "ai_generated" (AI/manual generation)
    persona_generation_source = Column(String(50), nullable=True, default="pipeline_run")
    
    # ICP data (from analyze_customers)
    personas = Column(JSONB)  # icp_synthesis.personas array
    clusters = Column(JSONB)  # Top clusters with lift values
    icp_analysis = Column(JSONB)  # icp_synthesis.icp_analysis
    detected_schema = Column(JSONB)  # CSV schema detection
    resolution_metrics = Column(JSONB)  # Resolution statistics
    
    # Enriched insights (from extract_icp_insights / V1 pipeline)
    enriched_insights = Column(JSONB)             # Segment-level: demographics, interests, financials for the whole category
    persona_enriched_insights = Column(JSONB)     # Per-persona breakdown: {"Persona A": {demographic: {...}, financial: {...}}, ...}
    
    # Cached metrics
    persona_metrics = Column(JSONB)  # {"persona_name": {"purchases": int, "revenue": int}}
    merchandise_affinity_data = Column(JSONB)
    food_beverage_affinity_data = Column(JSONB)
    messaging_recommendations_data = Column(JSONB)
    stadium_distance_data = Column(JSONB)
    
    # Cross-sell & persona overlap analytics
    cross_sell_likelihood = Column(JSONB)  # {"Season Ticket": "12.5%", "Suite Rental": "3.2%"}
    persona_overlap = Column(JSONB)        # {"Persona A": {"Persona B": 0.45, ...}}
    
    market_context = Column(Text)
    
    created_at = Column(DateTime, default=datetime.utcnow, index=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    data_source = relationship("DataSource", back_populates="icps")
    
    __table_args__ = (
        UniqueConstraint('data_source_id', 'category', 'pipeline_run_id', name='uq_icp_run'),
        Index('idx_icp_datasource_latest', 'data_source_id', 'created_at'),
    )


# ===========================
# UNIFIED LEAD TABLE
# ===========================

class Lead(Base):
    """Unified leads table - merges prospect_leads + new_leads"""
    __tablename__ = "leads"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    data_source_id = Column(Integer, ForeignKey("data_sources.id", ondelete="CASCADE"), nullable=False, index=True)
    
    # Source tracking
    lead_source = Column(String(50), nullable=False, index=True)  # "uploaded", "Audience AI"
    pipeline_run_id = Column(String(64), index=True)
    
    # Identity
    person_id = Column(String(255), index=True)
    email = Column(String(255), index=True)
    phone = Column(String(50))
    first_name = Column(String(255))
    last_name = Column(String(255))
    company_name = Column(String(500))
    title = Column(String(255))
    
    # Additional contact methods (from enrichment)
    phone1 = Column(String(50))
    phone2 = Column(String(50))
    phone3 = Column(String(50))
    email1 = Column(String(255))
    email2 = Column(String(255))
    email3 = Column(String(255))
    
    # Scoring & segmentation
    category = Column(String(255), nullable=False, index=True)
    persona = Column(String(255), index=True)
    best_segment_score = Column(Float)
    all_segment_scores = Column(JSONB)
    
    # Lead management
    is_contacted = Column(Boolean, default=False, nullable=False, index=True)
    is_deleted = Column(Boolean, default=False, nullable=False, index=True)
    
    # Enrichment data (full profile from get_person)
    full_profile = Column(JSONB)
    name = Column(JSONB)
    address = Column(JSONB)
    employment = Column(JSONB)
    demographic = Column(JSONB)
    financial = Column(JSONB)
    household = Column(JSONB)
    interest = Column(JSONB)
    lifestyle = Column(JSONB)
    political = Column(JSONB)
    purchase = Column(JSONB)
    content = Column(JSONB)
    intent = Column(JSONB)     # Intent categories / topics (used by persona-match scoring)
    affinity = Column(JSONB)   # Brand & category affinities (used by persona-match scoring)

    # ── Entity Type ──────────────────────────────────────────────────────────
    entity_type = Column(String(20), default="person", nullable=False)

    # ── Business Blobs (null for person leads) ───────────────────────────────
    about     = Column(JSONB, nullable=True)
    appstore  = Column(JSONB, nullable=True)
    digital   = Column(JSONB, nullable=True)
    funding   = Column(JSONB, nullable=True)
    hiring    = Column(JSONB, nullable=True)
    industry  = Column(JSONB, nullable=True)
    techstack = Column(JSONB, nullable=True)
    website   = Column(String(500), nullable=True)
    social    = Column(JSONB, nullable=True)

    # Messaging
    messaging_flow = Column(Text)
    description = Column(Text)
    
    created_at = Column(DateTime, default=datetime.utcnow, index=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    data_source = relationship("DataSource", back_populates="leads")
    
    __table_args__ = (
        Index('idx_lead_person_datasource', 'person_id', 'data_source_id'),
        Index('idx_lead_email_datasource', 'email', 'data_source_id'),
        Index('idx_lead_source_category', 'lead_source', 'category'),
    )


# ===========================
# CHAT SESSIONS
# ===========================

class ChatSession(Base):
    """Tracks ownership of LangGraph chat sessions by Clerk user ID."""
    __tablename__ = "chat_sessions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(String(255), unique=True, nullable=False, index=True)
    clerk_user_id = Column(String(255), nullable=False, index=True)
    title = Column(String(500), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


# ===========================
# DOMAIN MAPPINGS
# ===========================

class DomainMapping(Base):
    """Maps email domains to data sources for auto-provisioning users."""
    __tablename__ = "domain_mappings"

    id = Column(Integer, primary_key=True, autoincrement=True)
    domain = Column(String(255), unique=True, nullable=False, index=True)
    data_source_name = Column(String(255), ForeignKey("data_sources.name"), nullable=False, index=True)
    default_feature_access = Column(JSONB, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    data_source = relationship("DataSource", back_populates="domain_mappings")


# ===========================
# PIPELINE RUNS (Background job tracking)
# ===========================

class PipelineRun(Base):
    """
    Tracks background pipeline executions.

    Created immediately when a user submits a CSV. The pipeline runs
    asynchronously and updates this row with progress, results, or errors.
    Clients poll GET /api/automation/pipeline_runs/{id} (or use the SSE
    stream) to follow progress in real time.

    Status lifecycle: pending → in_progress → complete / failed
    """
    __tablename__ = "pipeline_runs"

    id = Column(String(64), primary_key=True)  # UUID — same value as pipeline_run_id elsewhere
    data_source_id = Column(Integer, ForeignKey("data_sources.id", ondelete="CASCADE"), nullable=False, index=True)

    # Status lifecycle: pending → in_progress → complete / failed
    status = Column(String(50), nullable=False, default="pending", index=True)
    current_step = Column(String(255))          # Human-readable step, e.g. "Resolving identities…"
    progress_pct = Column(Float, default=0.0)   # 0.0 → 100.0

    # Input metadata (stored so the frontend can display run history)
    filename = Column(String(500))
    total_input_rows = Column(Integer)
    detected_schema = Column(JSONB)

    # Results (populated on completion)
    segments_processed = Column(Integer)
    total_personas_generated = Column(Integer)
    segment_details = Column(JSONB)       # Per-category report dict
    enrichment_stats = Column(JSONB)
    warnings = Column(JSONB)

    # Error tracking
    error_message = Column(Text)
    error_step = Column(String(255))

    # Timing
    started_at = Column(DateTime)
    completed_at = Column(DateTime)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Who triggered it (Clerk user ID or email — optional until auth is wired)
    triggered_by = Column(String(255), nullable=True)

    # Relationships
    data_source = relationship("DataSource")


# ===========================
# DATABASE FUNCTIONS
# ===========================

def get_db():
    """Dependency for FastAPI to get database session"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    """Create all tables in the database"""
    Base.metadata.create_all(bind=engine)
    print("All tables created successfully in icp_dev!")
    
    # Print table summary
    print("\nCreated Tables:")
    print("  1. organizations")
    print("  2. users")
    print("  3. data_sources")
    print("  4. buyers")
    print("  5. icp_template")
    print("  6. leads")
    print("  7. chat_sessions")
    print("  8. pipeline_runs")
    print("  9. domain_mappings")




if __name__ == "__main__":
    print("Initializing Database...")
    init_db()