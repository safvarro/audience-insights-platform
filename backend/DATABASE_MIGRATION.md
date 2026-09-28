# Database Migration Guide - icp_dev

## Overview

This document explains the new normalized database schema for the ICP platform. The new schema (`icp_dev`) is a clean slate with improved structure, referential integrity, and multi-tenancy support.

---

## What's New?

### ✅ New Tables Added

1. **`organizations`** - Top-level entity that owns data sources
2. **`users`** - User accounts linked to organizations
3. **`data_sources`** - Normalized data source tracking (replaces string column)

### ✅ Tables Renamed/Merged

1. **`zoom_info_data` → `buyers`** - More accurate name
2. **`prospect_leads` + `new_leads` → `leads`** - Unified lead table

### ✅ Removed Columns

- **Buyer table**: Removed boolean category flags (`single_game`, `season_ticket`, etc.)
  - Reason: `category` string column already captures this
  
- **Lead table**: Removed `corporate_phone`
  - Reason: Redundant with `phone1`, `phone2`, `phone3`

---

## New Schema Architecture

### Hierarchy

```
Organization (1)
  ├── Users (N)
  └── Data Sources (N)
       ├── Buyers (N)
       ├── ICP Templates (N)
       └── Leads (N)
```

### Key Features

- **Multi-tenancy**: Organizations can have multiple users and data sources
- **Data isolation**: All data tables scoped by `data_source_id` (no user/org FKs in data tables)
- **Referential integrity**: Foreign keys with CASCADE delete
- **Pipeline versioning**: `pipeline_run_id` tracks ICP generation runs

---

## Table Details

### 1. Organizations

```sql
CREATE TABLE organizations (
    id SERIAL PRIMARY KEY,
    name VARCHAR(255) UNIQUE NOT NULL,
    slug VARCHAR(255) UNIQUE NOT NULL,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);
```

### 2. Users

```sql
CREATE TABLE users (
    id SERIAL PRIMARY KEY,
    organization_id INTEGER REFERENCES organizations(id) ON DELETE CASCADE,
    clerk_user_id VARCHAR(255) UNIQUE NOT NULL,
    email VARCHAR(255) UNIQUE NOT NULL,
    name VARCHAR(255),
    role VARCHAR(50) DEFAULT 'user',
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);
```

**Roles**: `user`, `admin`, `owner`

### 3. Data Sources

```sql
CREATE TABLE data_sources (
    id SERIAL PRIMARY KEY,
    organization_id INTEGER REFERENCES organizations(id) ON DELETE CASCADE,
    name VARCHAR(255) UNIQUE NOT NULL,
    display_name VARCHAR(255),
    description TEXT,
    total_buyers INTEGER DEFAULT 0,
    total_revenue NUMERIC(15,2) DEFAULT 0,
    last_pipeline_run_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),
    UNIQUE(organization_id, name)
);
```

### 4. Buyers (renamed from zoom_info_data)

```sql
CREATE TABLE buyers (
    id SERIAL PRIMARY KEY,
    data_source_id INTEGER REFERENCES data_sources(id) ON DELETE CASCADE,
    
    -- CSV columns
    product VARCHAR(500),
    company_name VARCHAR(500),
    first_name VARCHAR(255),
    last_name VARCHAR(255),
    job_title VARCHAR(255),
    employees INTEGER,
    sic_codes TEXT,
    linkedin_company_url TEXT,
    linkedin_contact_url TEXT,
    person_street VARCHAR(500),
    website VARCHAR(500),
    dropdown VARCHAR(255),
    
    -- Contact methods
    direct_phone VARCHAR(50),
    email_address VARCHAR(255),
    mobile_phone VARCHAR(50),
    resolved_email VARCHAR(255),
    
    -- Enrichment
    person_id VARCHAR(255),
    is_resolved BOOLEAN DEFAULT FALSE,
    quality_score FLOAT,
    resolution_source VARCHAR(100),
    enrichment_data JSONB,
    
    -- Derived
    category VARCHAR(255),
    revenue INTEGER,
    date_purchased TIMESTAMP,
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_buyer_person_category ON buyers(person_id, category);
CREATE INDEX idx_buyer_datasource_category ON buyers(data_source_id, category);
```

### 5. ICP Template

```sql
CREATE TABLE icp_template (
    id SERIAL PRIMARY KEY,
    data_source_id INTEGER REFERENCES data_sources(id) ON DELETE CASCADE,
    category VARCHAR(255) NOT NULL,
    workflow_id VARCHAR(255),
    csv_key VARCHAR(500),
    pipeline_run_id VARCHAR(64) DEFAULT 'legacy',
    
    -- ICP data (JSONB)
    personas JSONB,
    clusters JSONB,
    icp_analysis JSONB,
    detected_schema JSONB,
    resolution_metrics JSONB,
    enriched_insights JSONB,
    
    -- Cached metrics (JSONB)
    persona_metrics JSONB,
    merchandise_affinity_data JSONB,
    food_beverage_affinity_data JSONB,
    messaging_recommendations_data JSONB,
    stadium_distance_data JSONB,
    market_context TEXT,
    
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),
    
    UNIQUE(data_source_id, category, pipeline_run_id)
);

CREATE INDEX idx_icp_datasource_latest ON icp_template(data_source_id, created_at);
```

### 6. Leads (merged from prospect_leads + new_leads)

```sql
CREATE TABLE leads (
    id SERIAL PRIMARY KEY,
    data_source_id INTEGER REFERENCES data_sources(id) ON DELETE CASCADE,
    
    -- Source tracking
    lead_source VARCHAR(50) NOT NULL,  -- 'uploaded' | 'Audience AI'
    pipeline_run_id VARCHAR(64),
    
    -- Identity
    person_id VARCHAR(255),
    email VARCHAR(255),
    phone VARCHAR(50),
    first_name VARCHAR(255),
    last_name VARCHAR(255),
    company_name VARCHAR(500),
    title VARCHAR(255),
    
    -- Additional contacts
    phone1 VARCHAR(50),
    phone2 VARCHAR(50),
    phone3 VARCHAR(50),
    email1 VARCHAR(255),
    email2 VARCHAR(255),
    email3 VARCHAR(255),
    
    -- Scoring
    category VARCHAR(255) NOT NULL,
    persona VARCHAR(255),
    best_segment_score FLOAT,
    all_segment_scores JSONB,
    
    -- Lead management
    is_contacted BOOLEAN DEFAULT FALSE,
    is_deleted BOOLEAN DEFAULT FALSE,
    
    -- Enrichment (JSONB)
    full_profile JSONB,
    name JSONB,
    address JSONB,
    employment JSONB,
    demographic JSONB,
    financial JSONB,
    household JSONB,
    interest JSONB,
    lifestyle JSONB,
    political JSONB,
    purchase JSONB,
    content JSONB,
    
    -- Messaging
    messaging_flow TEXT,
    description TEXT,
    
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_lead_person_datasource ON leads(person_id, data_source_id);
CREATE INDEX idx_lead_email_datasource ON leads(email, data_source_id);
CREATE INDEX idx_lead_source_category ON leads(lead_source, category);
```

---

## Setup Instructions

### 1. Set Environment Variable

Add to your `.env` file:

```bash
DATABASE_URL_DEV=postgresql://postgres:your_password@localhost:5432/icp_dev
```

### 2. Create Database

```bash
# Using psql
psql -U postgres
CREATE DATABASE icp_dev;
\q
```

### 3. Run Initialization Script

```bash
cd ideal-customer-personna
python database_new.py
```

This will:
- Create all 6 tables
- Create indexes
- Insert seed data (test organization, user, data source)

### 4. Verify Setup

```bash
psql -U postgres -d icp_dev

# List tables
\dt

# Check organizations
SELECT * FROM organizations;

# Check users
SELECT * FROM users;

# Check data sources
SELECT * FROM data_sources;
```

---

## Migration Strategy (Optional)

If you want to migrate existing data from the old database:

### Step 1: Export Old Data

```bash
# Export zoom_info_data
pg_dump -U postgres -d railway -t zoom_info_data --data-only > buyers_export.sql

# Export icp_template
pg_dump -U postgres -d railway -t icp_template --data-only > icp_export.sql

# Export leads
pg_dump -U postgres -d railway -t prospect_leads --data-only > prospects_export.sql
pg_dump -U postgres -d railway -t new_leads --data-only > new_leads_export.sql
```

### Step 2: Transform & Load

```python
# Run transformation script (create this based on your needs)
python migrate_old_data.py
```

---

## Query Examples

### Get all data sources for an organization

```python
from database_new import DataSource

data_sources = db.query(DataSource).filter(
    DataSource.organization_id == org_id
).all()
```

### Get buyers for a data source

```python
from database_new import Buyer

buyers = db.query(Buyer).filter(
    Buyer.data_source_id == data_source_id,
    Buyer.category == "Season Ticket"
).all()
```

### Get latest ICP run

```python
from database_new import ICPTemplate

latest_icp = db.query(ICPTemplate).filter(
    ICPTemplate.data_source_id == data_source_id,
    ICPTemplate.category == "Single Game"
).order_by(ICPTemplate.created_at.desc()).first()
```

### Get leads by source

```python
from database_new import Lead

uploaded_leads = db.query(Lead).filter(
    Lead.data_source_id == data_source_id,
    Lead.lead_source == "uploaded",
    Lead.is_deleted == False
).all()
```

---

## Benefits of New Schema

✅ **Data integrity** - Foreign keys prevent orphaned records  
✅ **Multi-tenancy** - Organizations can isolate their data  
✅ **Better queries** - JOINs replace string filtering  
✅ **Scalability** - Normalized structure scales better  
✅ **Audit trail** - Track data source metadata  
✅ **Flexibility** - Easy to add new organizations/users  

---

## Next Steps

1. ✅ Create database (`icp_dev`)
2. ✅ Run `python database_new.py` to initialize
3. ⏳ Update API endpoints to use new models
4. ⏳ Create CRUD helpers for new tables
5. ⏳ Update frontend to use new schema

---

## Support

For questions or issues:
- Check table relationships in `database_new.py`
- Review indexes for query optimization
- Use `init_db()` to recreate tables if needed
