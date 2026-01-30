# ICP Platform — Backend API

> **Ideal Customer Profile Generator** — FastAPI backend for building, enriching, and scoring B2B audience personas from buyer data.

---

## Table of Contents

1. [Overview](#overview)
2. [Architecture](#architecture)
3. [Project Structure](#project-structure)
4. [Database Schema](#database-schema)
5. [Getting Started](#getting-started)
6. [API Reference](#api-reference)
7. [Authentication & Multi-Tenancy](#authentication--multi-tenancy)
8. [Setting Up a New Data Source](#setting-up-a-new-data-source)
9. [Environment Variables](#environment-variables)
10. [Development](#development)

---

## Overview

This backend powers the ICP (Ideal Customer Profile) platform — a B2B audience intelligence tool built around sports/event ticketing data. It uses the **External Data** platform (`api.externaldata.ai`) for identity resolution and persona enrichment.

Core capabilities:

- Ingests buyer transaction data (CSV uploads)
- Runs an AI pipeline that clusters buyers into segments and generates named personas per segment
- Enriches every persona with demographic, financial, lifestyle, sports affinity, and stadium distance data via External Data MCP
- Scores uploaded lead lists against ICP templates
- Generates new leads for any persona using External Data audience generation (`Audience AI`)
- Serves AI-powered chat for exploring persona insights via Slack or a browser UI

---

## Architecture

The codebase follows a strict **4-layer architecture**:

```
HTTP Request
    │
    ▼
routes/          ← FastAPI routers — input validation, HTTP status codes only
    │
    ▼
services/        ← Business logic — orchestrates crud calls, formats responses
    │
    ▼
crud/            ← Database access — plain SQLAlchemy queries, no business logic
    │
    ▼
database.py      ← SQLAlchemy ORM models — single source of truth for schema
```

**Rule:** each layer only talks to the layer directly below it. Routes delegate business logic to `services/`. Services never import from `routes/`. Routes may use `crud/` for thin data lookups (e.g. `data_sources.get_data_source_id_by_name`) but all business logic lives in `services/`.

### Code Conventions — Where Does This Code Go?

| What you're writing | Where it belongs |
|---|---|
| A `@router.get(...)` / `@router.post(...)` endpoint handler | `routes/` |
| Parsing a query param, validating input, returning HTTP 400/404/500 | `routes/` |
| A Pydantic request or response model | `routes/schemas.py` |
| Any logic that calls a DB, an LLM, or another service | `services/` |
| Building a response dict that combines multiple DB queries | `services/` |
| A raw SQLAlchemy query (SELECT, INSERT, UPDATE, DELETE) | `crud/` |
| A helper used by multiple services (phone normalisation, sanitise NaN, etc.) | `core/processing.py` |
| An OpenAI API call or prompt construction | `core/openai_client.py` |
| A External Data MCP call | `core/mcp_client.py` |
| A config constant read from `.env` | `core/config.py` |

> ⚠ **Common mistake to avoid:** do NOT put helper functions inside a route file unless they are thin HTTP-error wrappers (`try/except HTTPException`). If a function does business logic or data manipulation, it belongs in `services/`.

### Supporting modules

| Directory | Purpose |
|---|---|
| `core/` | Shared utilities: External Data MCP client, OpenAI client, enrichment helpers, lead processing, config |
| `src/react_agent/` | LangGraph agent powering the AI chat interface |
| `templates/` | Server-side HTML pages (chat interface, data source setup) |
| `static/` | Static assets |

---

## Project Structure

```
ideal-customer-personna/
│
├── main.py                     # FastAPI app, router registration, lifespan
├── database.py                 # All ORM models + get_db dependency + init_db()
│
├── routes/                     # FastAPI routers — HTTP concerns only
│   ├── __init__.py             # Exports all routers
│   ├── schemas.py              # Pydantic request/response models
│   ├── dependencies.py         # Shared FastAPI dependencies: JWT Bearer auth + Data-Source header
│   ├── icp.py                  # GET /api/icp, /categories, /personas, /audience, /data-sources, /pipeline-runs
│   ├── leads.py                # GET/POST /api/leads, /prospects, /lead_scoring, /new_leads
│   ├── pipeline.py             # POST /api/automation/run_pipeline
│   ├── analytics.py            # GET /api/trends/revenue
│   ├── admin.py                # Data source CRUD + /provision (org & user CRUD reserved)
│   ├── chat.py                 # AI chat interface routes
│   └── onboarding_chat.py      # Onboarding chat UI routes
│
├── services/                   # Business logic — orchestrates crud calls
│   ├── __init__.py             # Exports all service modules
│   ├── icp_service.py          # ICP template queries, persona metrics, sports affinity helpers
│   ├── lead_service.py         # Lead scoring, generation, and status updates
│   ├── analytics_service.py    # Trend and revenue analytics
│   ├── pipeline_service.py     # Pipeline orchestration (CSV → resolve → cluster → persona)
│   ├── organization_service.py # Org CRUD (reserved for future multi-tenancy)
│   ├── user_service.py         # User CRUD (reserved for future multi-tenancy)
│   ├── data_source_service.py  # Data source management
│   ├── domain_mapping_service.py # Email domain → data source auto-provisioning
│   └── onboarding_service.py   # Onboarding chat logic
│
├── crud/                       # Database access — plain SQLAlchemy queries
│   ├── __init__.py             # Exports all CRUD modules
│   ├── buyers.py               # Buyer purchase queries (metrics, upsell, cross-sell)
│   ├── icps.py                 # ICP template reads and writes
│   ├── leads.py                # Lead upsert and queries
│   ├── pipeline_runs.py        # Pipeline run status tracking
│   ├── organizations.py        # Organization DB operations (reserved for future use)
│   ├── users.py                # User DB operations (reserved for future use)
│   ├── data_sources.py         # Data source DB operations
│   └── domain_mappings.py      # Domain mapping DB operations
│
├── core/                       # Shared utilities
│   ├── __init__.py             # Re-exports all core functions
│   ├── config.py               # Centralised settings (reads from .env) — EXTERNAL_API_KEY, EXTERNAL_API_URL
│   ├── mcp_client.py           # External Data MCP tool caller (resolve_identities, get_person, etc.)
│   ├── openai_client.py        # OpenAI client wrapper + trait insight generation
│   ├── enrichment.py           # Persona enrichment helpers (CSV-based V2)
│   ├── processing.py           # Data normalisation, sanitisation, phone/category helpers
│   ├── scoring.py              # Lead-to-persona scoring and persona overlap calculation
│   └── stadium_distance_calculation.py  # Buyer distance from configured stadium
│
├── src/react_agent/            # LangGraph AI agent
│   ├── graph.py                # LangGraph agent definition
│   ├── external_tools.py       # Agent tools (query personas, export leads, etc.)
│   ├── prompts.py              # System prompts
│   └── configuration.py        # Agent configuration
│
├── scripts/                    # One-off seed and migration scripts
│
└── templates/                  # Server-side HTML pages
    ├── onboarding_chat.html    # Onboarding chat interface
    └── ...
```

---

## Database Schema

> The schema lives entirely in `database.py`. That file is the single source of truth — schemas, services, and crud all derive their field names from it.

### Tables

#### `data_sources` ← primary scoping unit
The most important table. All buyers, ICPs, and leads are scoped to a `data_source_id`.

| Column | Type | Notes |
|---|---|---|
| `id` | Integer PK | |
| `name` | String(255) unique | Slug-style: `"zoom-info"`, `"indy-11"`. This is the `Data-Source` header value. |
| `display_name` | String(255) | Human-readable label (auto-filled from name) |
| `description` | Text | |
| `organization_id` | Integer FK nullable | Optional link to an org — not required today |
| `total_buyers` | Integer | Updated after pipeline runs |
| `total_revenue` | Numeric(15,2) | |
| `last_pipeline_run_at` | DateTime | |

#### `organizations` ← reserved for future multi-tenancy
| Column | Type | Notes |
|---|---|---|
| `id` | Integer PK | |
| `name` | String(255) unique | |
| `slug` | String(255) unique | |
| `description` | Text nullable | |

> **Note:** Clerk manages organizations on the frontend. This table exists so we can link data sources to orgs when multi-tenancy is activated. Currently unused by any active API flows.

#### `users` ← reserved for future multi-tenancy
| Column | Type | Notes |
|---|---|---|
| `id` | Integer PK | |
| `email` | String(255) unique | |
| `name` | String(255) nullable | |
| `role` | String(50) | `"user"` \| `"admin"` \| `"owner"` |
| `organization_id` | Integer FK nullable | Optional org link |
| `clerk_user_id` | String(255) nullable | Clerk ID — stored only if backend lookups are needed |

> **Note:** Clerk manages users on the frontend. This table exists for future backend-side user metadata. Currently unused by any active API flows.

#### `buyers`
Raw purchase/transaction records. Enriched with `person_id` via External Data resolve. Scoped by `data_source_id`.

#### `icp_template`
AI-generated ICP output per `(data_source_id, category, pipeline_run_id)`. Contains personas, clusters, enriched insights, sports affinity, stadium distance data, and all derived affinity/messaging data.

#### `leads`
Unified leads table — merges uploaded/scored leads and AI-generated leads.
Distinguished by `lead_source` column: `"uploaded"` | `"Audience AI"`. Scoped by `data_source_id`.

---

## Getting Started

### Prerequisites

- Python 3.11+
- PostgreSQL (`icp-dev` database)
- [uv](https://github.com/astral-sh/uv) (recommended) or pip

### Install & run

```bash
cd ideal-customer-personna

# Install dependencies
uv sync
# or: pip install -r requirements.txt

# Copy and fill environment variables
cp .env.example .env   # edit DATABASE_URL, OPENAI_API_KEY, EXTERNAL_API_KEY, etc.

# Create DB tables (init_db is defined inside database.py)
python -c "from database import init_db; init_db()"

# Start the API server
uvicorn main:app --reload --port 8000
```

API docs: http://localhost:8000/docs  
Data source setup: http://localhost:8000/onboarding

---

## API Reference

All data endpoints require a `Data-Source` HTTP header identifying which dataset to query:

```
Data-Source: zoom-info
```

This value must match a `name` in the `data_sources` table.  
Use `GET /api/admin/data-sources` to list available data sources.

### ICP & Personas

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/icp` | List all ICPs or get full details for a category |
| `GET` | `/api/personas` | Get personas with live purchase + revenue metrics |
| `GET` | `/api/audience` | Buyer counts and revenue by category |
| `GET` | `/api/categories` | List all segments for a data source |
| `GET` | `/api/data-sources` | List available data sources |
| `GET` | `/api/pipeline-runs` | List pipeline run history |

### Leads & Prospects

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/prospects` | Unified leads list with cursor-based pagination |
| `PATCH` | `/api/prospects/{id}` | Update single lead (contacted / deleted) |
| `PATCH` | `/api/prospects` | Bulk update leads |
| `GET` | `/api/prospects/stats/summary` | Lead counts by category and source |
| `GET` | `/api/leads` | AI-generated leads (lead_source = "Audience AI") |
| `GET` | `/api/leads/ranked` | Uploaded leads sorted by ICP score |
| `POST` | `/api/lead_scoring` | Upload CSV → score against ICP templates |
| `POST` | `/api/new_leads` | Generate new leads for a persona via External Data |
| `POST` | `/api/discover_leads` | Discover leads via natural language query (trait_search → entity_find → enrich) |
| `POST` | `/api/leads/generate-reason` | AI-generated explanation for a lead |

### Pipeline

| Method | Path | Description |
|---|---|---|
| `POST` | `/api/automation/run_pipeline` | Run the full ICP generation pipeline |

### Analytics

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/trends/revenue` | Revenue over time by category (daily / weekly / monthly) |

### Admin — Data Sources (active)

| Method | Path | Description |
|---|---|---|
| `POST` | `/api/admin/provision` | Quick-create a data source in one call |
| `POST` | `/api/admin/data-sources` | Create data source |
| `GET` | `/api/admin/data-sources` | List all data sources (filter by `?organization_id=N`) |
| `GET` | `/api/admin/data-sources/{id}` | Get data source by ID |
| `PUT` | `/api/admin/data-sources/{id}` | Update data source |
| `DELETE` | `/api/admin/data-sources/{id}` | Delete data source |

### Admin — Organizations & Users (reserved for future multi-tenancy)

| Method | Path | Description |
|---|---|---|
| `POST/GET/PUT/DELETE` | `/api/admin/organizations` | Organization CRUD |
| `POST/GET/PUT/DELETE` | `/api/admin/users` | User CRUD |

### Chat

| Method | Path | Description |
|---|---|---|
| `POST` | `/api/chat` | Send message to AI agent |
| `GET` | `/api/chat/history/{session_id}` | Retrieve full message history for a session |
| `GET` | `/chat/{session_id}` | Open chat UI (legacy path — also available at `/api/chat/{session_id}`) |

### File Exports

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/download-export/{filename}` | Download a CSV export generated by the AI agent (expires after 10 min) |

### Slack

| Method | Path | Description |
|---|---|---|
| `POST` | `/slack/events` | Handle Slack app mentions and direct messages |
| `POST` | `/slack/interactions` | Handle Slack interactive components (buttons, modals) |
| `GET` | `/slack/config/datasource` | Get the data source the Slack bot is currently using 🔒 Auth required |
| `POST` | `/slack/config/datasource` | Change the data source the Slack bot uses 🔒 Auth required |

---

## Authentication & Multi-Tenancy

The backend uses **HS256 JWT Bearer token authentication** on all protected routes.
Local development uses `SKIP_AUTH=true` to bypass auth entirely — no token needed.

### Auth endpoints (public — no token required)

| Method | Path | Description |
|---|---|---|
| `POST` | `/api/auth/token` | Login with username + password → signed 24h JWT |
| `POST` | `/api/auth/refresh` | Swap a valid token for a fresh one |
| `GET` | `/api/auth/me` | Verify token and see expiry countdown |

### How it works

```
Local dev  (SKIP_AUTH=true)   → all routes open, no token needed
Staging / Prod (SKIP_AUTH=false):

1. POST /api/auth/token  { username, password }  →  { access_token }
2. All protected requests:  Authorization: Bearer <access_token>
3. Expired / missing token  →  401 Unauthorized
```

The chat and onboarding HTML templates handle this automatically:
- Show a login overlay on first visit (bypassed in dev mode)
- Store the token in `localStorage` after login
- Auto-prompt again if a 401 is received

### Slack webhook exception

`POST /slack/events` and `/slack/interactions` use **Slack HMAC signature verification** instead of JWT — Slack's servers call these endpoints and can't send a Bearer token. The Slack config endpoints (`GET/POST /slack/config/datasource`) **do** require a JWT token.

### Multi-tenancy (future)

The `Organization` and `User` tables exist in the DB for when multi-tenancy is needed. When activated:
- `DataSource.organization_id` (currently nullable) will be set to enforce data isolation
- User roles (`owner`, `admin`, `user`) will control access per org
- The `clerk_user_id` field on `User` will link Clerk identities to backend records

Until then, data isolation is based purely on the `Data-Source` header. Each data source is a completely separate dataset.

---

## Setting Up a New Data Source

Navigate to `http://localhost:8000/onboarding` for the interactive data source creation tool.

This page calls `POST /api/admin/provision` which creates a new data source and returns the ready-to-use `Data-Source` header.

**Via API directly:**

```
POST /api/admin/provision
{
  "data_source_name": "zoom-info",
  "data_source_display_name": "Zoom Info Buyers",   // optional
  "data_source_description": "Enriched B2B data"    // optional
}

→ {
    "status": "success",
    "data_source": { "id": 1, "name": "zoom-info", ... },
    "api_header": "Data-Source: zoom-info"
  }
```

After this, load buyer data via the pipeline and run `POST /api/automation/run_pipeline`.

---

## Environment Variables

See `.env.example` for the full template. Copy it to `.env` and fill in your values.

| Variable | Required | Description |
|---|---|---|
| `DATABASE_URL` | ✅ | PostgreSQL connection string for all tables (buyers, ICPs, leads, chat persistence) |
| `OPENAI_API_KEY` | ✅ | OpenAI API key for ICP generation, trait insights, and chat |
| `EXTERNAL_API_KEY` | ✅ | External Data API key for identity resolution and persona enrichment |
| `EXTERNAL_API_URL` | Optional | External Data MCP base URL (defaults to `https://api.externaldata.ai/mcp`) |
| **Auth** | | |
| `API_USERNAME` | ✅ prod | Login username (default: `super_admin`) |
| `API_PASSWORD` | ✅ prod | Login password — **no default, must be set when `SKIP_AUTH=false`** |
| `JWT_SECRET_KEY` | ✅ prod | Secret key for signing JWTs — **no default, must be set when `SKIP_AUTH=false`** |
| `JWT_ALGORITHM` | Optional | JWT algorithm (default: `HS256`) |
| `JWT_EXPIRE_HOURS` | Optional | Token lifetime in hours (default: `24`) |
| `SKIP_AUTH` | Optional | `true` = bypass auth in local dev; `false` = enforce JWT (default: `false`) |
| **Slack** | | |
| `SLACK_BOT_TOKEN` | Optional | Slack bot token for the Slack integration |
| `SLACK_SIGNING_SECRET` | Optional | Slack signing secret for request verification |
| `SLACK_DATA_SOURCE` | Optional | Default data source for the Slack bot (default: `test-1`). Can be overridden at runtime via `POST /slack/config/datasource` — resets on restart |

---

## Development

```bash
# Run with hot reload
uvicorn main:app --reload --port 8000


# Initialize / reset the database (init_db is in database.py)
python -c "from database import init_db; init_db()"

```

### Smoke test: Anthropic → OpenAI fallback

This project is configured to **fall back to OpenAI if Anthropic raises any exception** in:
- the LangGraph chat agent (`src/react_agent/graph.py`)
- the onboarding pipeline (`services/onboarding_service.py`)

To test it locally:

1) Ensure you have a working OpenAI key in your environment (`OPENAI_API_KEY`).

2) Start the server with an intentionally invalid Anthropic key (so Anthropic calls fail immediately):

```bash
cd ideal-customer-personna

# macOS/Linux (one command, does not modify your .env file)
ANTHROPIC_API_KEY=invalid OPENAI_API_KEY="$OPENAI_API_KEY" uvicorn main:app --reload --port 8000
```

3) Trigger each flow:
- **Chat agent**: open `http://localhost:8000/chat/<any_session_id>` (or call `POST /api/chat`) and send a message. It should still respond (via OpenAI fallback).
- **Onboarding pipeline**: use the onboarding UI (`/onboarding`) and proceed until it runs persona/analysis generation; it should still complete (via OpenAI fallback).

4) Check logs for fallback indicators:
- `llm_fallback async: primary failed; invoking fallback ... label=react_agent.call_model ...`
- `llm_fallback sync: primary failed; invoking fallback ... label=<onboarding_label> ...`

### Adding a new endpoint

1. Add the Pydantic schema to `routes/schemas.py`
2. Add the business logic function to the appropriate `services/` file
3. If DB access is needed, add a function to `crud/`
4. Add the route handler to the appropriate `routes/` file
5. Register the router in `routes/__init__.py` and `main.py` if it's new

### Key design decisions

- **`Data-Source` header** — used instead of a URL path segment (`/api/{data_source}/icp`) to keep URLs clean and backwards-compatible with the frontend
- **Single `leads` table** — uploaded leads and AI-generated leads coexist in one table, distinguished by `lead_source` (`"uploaded"` | `"Audience AI"`). This eliminates join complexity and simplifies pagination
- **`pipeline_run_id` on ICPs and leads** — allows multiple pipeline runs to coexist in the DB; the frontend can pin to a specific run or always get the latest
- **Nullable `organization_id` on `DataSource`** — data sources exist standalone today. When multi-tenancy is needed, set this FK to enforce org-level isolation
- **JWT Bearer auth on the backend** — `POST /api/auth/token` issues signed HS256 tokens. `SKIP_AUTH=true` bypasses all checks for local dev. `API_PASSWORD` and `JWT_SECRET_KEY` have no defaults and must be set in production — the app refuses to start if they are missing
- **External Data for enrichment** — `EXTERNAL_API_KEY` / `EXTERNAL_API_URL` power all identity resolution (`resolve_identities`), profile enrichment (`get_person`), and audience generation (`analyze_customers`, `generate_audience`). The `EXTERNAL_API_URL` defaults to `https://api.externaldata.ai/mcp`
- **Stadium distance** — `core/stadium_distance_calculation.py` computes buyer distances from the configured stadium. The stadium config lives in `core/config.py` and can be updated for your venue
