"""
Application Configuration and Constants
Centralized configuration for the ICP platform
"""
import os

# External MCP API Configuration
EXTERNAL_API_URL = os.getenv("EXTERNAL_API_URL", "https://api.externaldata.ai/mcp")
EXTERNAL_API_URL_V2 = os.getenv("EXTERNAL_API_URL_V2", "https://api.externaldata.xyz/v2/mcp")
EXTERNAL_API_KEY = os.getenv("EXTERNAL_API_KEY")

# Sales Team Configuration
SALES_REPS = [
    "Alex Chen",
    "Sarah Johnson",
    "Mike Rodriguez",
    "Emily Davis",
    "James Wilson"
]

# Enrichment domains supported by the External Data V2 API.
# NOTE: 'id' was removed because External's V2 schema dropped it from the
# entity_enrich `domains` enum. Sending 'id' causes the entire batch to fail
# with `MCP error -32602: invalid_enum_value`, which produced 0/N enriched
# rows and N/A Name/Email/Phone in the lead tables.
ENRICH_DOMAINS = [
    'address', 'affinity', 'content', 'demographic', 'email', 'employment',
    'financial', 'household', 'intent', 'interest', 'lifestyle',
    'maid', 'name', 'phone', 'political', 'purchase',
]


# ── Business/Person entity-type constants ────────────────────────────────────
# Domains valid ONLY for business entity_enrich. Sending person-only domains
# (demographic, financial, etc.) to a business entity returns MCP error -32602.
BUSINESS_ENRICH_DOMAINS = [
    "name", "phone", "address", "website", "social",
    "about", "appstore", "digital", "funding",
    "hiring", "industry", "techstack",
]

# Identifier types per entity_type for entity_find_by_expression
BUSINESS_IDENTIFIER_TYPES = ["name", "phone", "address", "website", "social"]
PERSON_IDENTIFIER_TYPES   = ["email", "phone", "name"]

# Trait domains that unambiguously identify entity type.
# Shared/identifier domains (name, phone, address, email, website, social) abstain.
PERSON_TRAIT_DOMAINS = frozenset([
    "demographic", "financial", "household", "lifestyle", "political",
    "affinity", "interest", "content", "maid", "intent", "purchase", "employment",
])
BUSINESS_TRAIT_DOMAINS = frozenset([
    "about", "industry", "funding", "hiring", "techstack", "appstore", "digital",
])

# Trait-only domains — used for group_entities_by_trait + calculate_trait_lift
# Excludes contact/identity domains (address, email, maid, name, phone)
TRAIT_DOMAINS = [
    'affinity', 'content', 'demographic', 'employment', 'financial',
    'household', 'intent', 'interest', 'lifestyle', 'political', 'purchase',
]

# Domain → Buyer DB column name mapping
# Some domains need different DB column names to avoid conflicts with existing columns
DOMAIN_TO_DB_COLUMN = {
    'address': 'address_data', 'affinity': 'affinity_data', 'content': 'content_data',
    'demographic': 'demographic_data', 'email': 'email_enrichment_data',
    'employment': 'employment_data', 'financial': 'financial_data',
    'household': 'household_data', 'id': 'id_enrichment_data',
    'intent': 'intent_data', 'interest': 'interest_data', 'lifestyle': 'lifestyle_data',
    'maid': 'maid_data', 'name': 'name_data', 'phone': 'phone_enrichment_data',
    'political': 'political_data', 'purchase': 'purchase_enrichment_data',
}

# Domain column mapping for persona scoring (domain → CSV enrichment column suffix)
DOMAIN_COLUMNS = {
    'demographic': '_demographic', 'affinity': '_affinity', 'content': '_content',
    'employment': '_employment', 'financial': '_financial', 'household': '_household',
    'id': '_id', 'intent': '_intent', 'interest': '_interest', 'lifestyle': '_lifestyle',
    'political': '_political', 'purchase': '_purchase',
}

# ── Lead source constants ─────────────────────────────────────────────────────
LEAD_SOURCE_UPLOADED = "uploaded"
LEAD_SOURCE_GENERATED = "Audience AI"

# ── LLM response formatting (shared prompt snippet) ───────────────────────────
# Used in system prompts to keep list formatting consistent across the product.
LLM_BULLET_LIST_FORMATTING = (
    "Formatting requirements:\n"
    "- When you present multiple options, capabilities, or action items, ALWAYS use a bullet list.\n"
    "- Each bullet MUST be on its own line and start with '- ' at the beginning of the line.\n"
    "- Never write inline bullets after text like 'under:' or 'variant:' (bad: 'under: - Domain: ...').\n"
    "- Always add a blank line before starting a bullet list.\n"
    "- Do NOT compress lists into a single sentence or paragraph.\n"
    "\n"
    "When presenting a matched trait or similar key/value triples, use a table:\n"
    "| Field | Value |\n"
    "|---|---|\n"
    "| Domain | <domain> |\n"
    "| Trait name | <trait_name> |\n"
    "| Value | <value> |\n"
)

# ── LLM token / context limits (env-overridable) ─────────────────────────────
# Defaults sized for GPT-5.4 (≥128K input tokens, generous output budget).
# Older 800/24K caps were truncating trait_search payloads to ~284 chars and
# clipping replies mid-table, so we lift them substantially. Override via env.
LLM_MAX_OUTPUT_TOKENS = int(os.getenv("LLM_MAX_OUTPUT_TOKENS", "4000"))
# Approximate input token limit via character budget (≈ 4 chars/token typical English).
# 400K chars ≈ 100K tokens — GPT-5.4 supports 128K+ input tokens. The previous
# 200K char budget was too tight and caused _trim_messages_to_character_budget
# to aggressively compress current-turn tool results (e.g. 51K ICP payloads
# crushed to 240 chars) before the LLM ever saw them.
LLM_MAX_INPUT_CHARS = int(os.getenv("LLM_MAX_INPUT_CHARS", "400000"))
# LangGraph steps per user message (each model→tools loop uses multiple steps).
LANGGRAPH_RECURSION_LIMIT = int(os.getenv("LANGGRAPH_RECURSION_LIMIT", "100"))

# ICP signal thresholds (for extract_icp_signals)
LIFT_DISTINCTIVE = 2.0
LIFT_NOTABLE = 1.5
LIFT_EXCLUSION = 0.5
MIN_PREVALENCE = 0.05

# Persona scoring weights (for score_lead_against_persona)
NAME_WEIGHT = 1.0
VALUE_WEIGHT = 1.5
PERSONA_THRESHOLD = 0.20
SEPARATION_THRESHOLD = 0.05  # If top 2 scores within 5%, assign 'Multi-Persona'
MAX_PERSONAS_PER_LEAD = 2    # Max personas a single lead can belong to

# Batch sizes for DB operations
BUYER_BATCH_SIZE = 500
UPDATE_BATCH_SIZE = 1000

# Sports / Entertainment keywords for category detection
SPORTS_KEYWORDS = [
    'sport', 'sports', 'fan', 'game', 'games', 'team', 'teams', 'league',
    'nfl', 'nba', 'mlb', 'nhl', 'mls', 'soccer', 'football', 'basketball',
    'baseball', 'hockey', 'tennis', 'golf', 'racing', 'ufc', 'mma',
    'entertainment', 'concert', 'event', 'venue', 'stadium', 'arena',
]

# Human-readable descriptions for External cluster field keys
CLUSTER_FIELD_DESCRIPTIONS: dict[str, str] = {
    'domain': 'Data domain (e.g. demographic, financial)',
    'trait_name': 'Attribute name within the domain',
    'trait_value': 'Specific value for the attribute',
    'audience_prevalence': 'Share of segment audience with this trait',
    'world_prevalence': 'Share of general population with this trait',
    'lift': 'Ratio of audience prevalence to world prevalence',
    'under_represented': 'True if lift < 1 (trait is less common in segment)',
    'trait_hash': 'Unique hash identifier for this trait/value pair',
}

# Stadium Configuration for Distance Calculations
STADIUMS = {
    "default_stadium": {
        "stadium_name": "Default Stadium",
        "stadium_address": "123 Main St, City, ST 00000",
        "coords": (39.0, -86.0),
    }
}

# Distance Binning Configuration
DISTANCE_BINS = [0, 25, 100, 250, float("inf")]
DISTANCE_LABELS = ["0-25 miles", "25-100 miles", "100-250 miles", "250+ miles"]
MEDIAN_MEAN_CAP_MILES = 700

# ── Slack Configuration ──────────────────────────────────────────────────────
# Default data source for the Slack bot. Can be overridden at runtime via

SLACK_DATA_SOURCE = os.getenv("SLACK_DATA_SOURCE", "test-1")

# ── JWT / Auth Configuration ─────────────────────────────────────────────────
# SKIP_AUTH=true  → local dev only, no token required


API_USERNAME     = os.getenv("API_USERNAME",  "super_admin")
API_PASSWORD     = os.getenv("API_PASSWORD")        # NO default — must be set in env
JWT_SECRET_KEY   = os.getenv("JWT_SECRET_KEY")      # NO default — must be set in env
JWT_ALGORITHM    = os.getenv("JWT_ALGORITHM",    "HS256")
JWT_EXPIRE_HOURS = int(os.getenv("JWT_EXPIRE_HOURS", "24"))
SKIP_AUTH        = os.getenv("SKIP_AUTH",        "false").lower() == "true"

# ── Startup validation ────────────────────────────────────────────────────────
# Raise a clear error at import time if required secrets are missing in
# non-dev mode, rather than silently using None or a known-weak default.
if not SKIP_AUTH:
    missing = [k for k, v in [("API_PASSWORD", API_PASSWORD), ("JWT_SECRET_KEY", JWT_SECRET_KEY)] if not v]
    if missing:
        raise RuntimeError(
            f"Missing required environment variable(s): {', '.join(missing)}. "
            "Set them in your .env file or Railway environment variables. "
            "See .env.example for the full list of required variables."
        )


# ── Generation Fallback Configuration ───────────────────────────────────────
# Used by _extract_demographics_csv() to fill in rows that have no
# generation value from the enrichment API (2:1 Millennial-to-Gen-Z ratio).
GENERATION_FALLBACK_MILLENNIAL_PROBABILITY = 0.67  # 67% → Millennial

GENERATION_FALLBACK_OPTIONS = [
    {
        "label": "1. Millennials (1981-1996)",
        "age_info": {
            "birth_years": "1981-1996",
            "age_range": "30-45 years",
            "min_age": 30,
            "max_age": 45,
            "avg_age": 37,
            "generation_name": "1. Millennials (1981-1996)",
        },
    },
    {
        "label": "0. Gen Z (1997-2009)",
        "age_info": {
            "birth_years": "1997-2009",
            "age_range": "17-29 years",
            "min_age": 20,
            "max_age": 29,
            "avg_age": 25,
            "generation_name": "0. Gen Z (1997-2009)",
        },
    },
]
