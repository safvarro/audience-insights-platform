"""
Core Utilities Package — V2
Centralized utility functions for the ICP platform
"""

# ── Configuration and Constants ──────────────────────────────────────────────
from .config import (
    EXTERNAL_API_URL,
    EXTERNAL_API_URL_V2,
    EXTERNAL_API_KEY,
    SALES_REPS,
    ENRICH_DOMAINS,
    TRAIT_DOMAINS,
    DOMAIN_TO_DB_COLUMN,
    DOMAIN_COLUMNS,
    LIFT_DISTINCTIVE,
    LIFT_NOTABLE,
    LIFT_EXCLUSION,
    MIN_PREVALENCE,
    NAME_WEIGHT,
    VALUE_WEIGHT,
    PERSONA_THRESHOLD,
    SEPARATION_THRESHOLD,
    BUYER_BATCH_SIZE,
    UPDATE_BATCH_SIZE,
    STADIUMS,
    DISTANCE_BINS,
    DISTANCE_LABELS,
    MEDIAN_MEAN_CAP_MILES,
    SPORTS_KEYWORDS,
    CLUSTER_FIELD_DESCRIPTIONS,
)

# ── Data Processing ──────────────────────────────────────────────────────────
from .processing import (
    normalize_phone,
    normalize_category,
    normalize_category_name,
    assign_sales_rep,
    sanitize_slack_message,
    sanitize_nan,
    clean_json,
    safe_val,
)

# ── MCP Client (V1 + V2) ────────────────────────────────────────────────────
from .mcp_client import (
    call_mcp_tool,
    call_mcp_tool_v2,
    call_with_retry,
    parse_mcp_response,
    generate_upload_url,
    resolve_and_enrich_rows,
    group_entities_by_trait,
    calculate_trait_lift,
    geocode_location,
    entity_find,
    entity_enrich,
    trait_search,
    entity_find_by_expression,
)

# ── OpenAI Client ────────────────────────────────────────────────────────────
from .openai_client import (
    openai_client,
    discover_columns_with_llm,
    generate_market_context_llm,
    generate_trait_insight,
    extract_icp_signals,
    organize_traits_for_prompt,
    generate_personas_from_traits,
    validate_persona_hashes,
)

# ── Enrichment (CSV-based V2) ───────────────────────────────────────────────
from .enrichment import (
    calculate_percentages,
    calculate_percentages_with_others,
    parse_generation_to_age_range,
    categorize_age,
    extract_enriched_insights_from_csv,
)

# ── Stadium Distance (CSV-based V2) ─────────────────────────────────────────
from .stadium_distance_calculation import calculate_stadium_distances

# ── Persona Scoring ─────────────────────────────────────────────────────────
from .scoring import (
    score_lead_against_persona,
    score_leads_against_personas,
    calculate_persona_overlap,
)

__all__ = [
    # Config
    'EXTERNAL_API_URL', 'EXTERNAL_API_URL_V2', 'EXTERNAL_API_KEY', 'SALES_REPS',
    'ENRICH_DOMAINS', 'TRAIT_DOMAINS', 'DOMAIN_TO_DB_COLUMN', 'DOMAIN_COLUMNS',
    'LIFT_DISTINCTIVE', 'LIFT_NOTABLE', 'LIFT_EXCLUSION', 'MIN_PREVALENCE',
    'NAME_WEIGHT', 'VALUE_WEIGHT', 'PERSONA_THRESHOLD', 'SEPARATION_THRESHOLD',
    'BUYER_BATCH_SIZE', 'UPDATE_BATCH_SIZE',
    'STADIUMS', 'DISTANCE_BINS', 'DISTANCE_LABELS', 'MEDIAN_MEAN_CAP_MILES',
    'SPORTS_KEYWORDS', 'CLUSTER_FIELD_DESCRIPTIONS',
    # Processing
    'normalize_phone', 'normalize_category', 'normalize_category_name',
    'assign_sales_rep', 'sanitize_slack_message', 'sanitize_nan', 'clean_json',
    'safe_val',
    # MCP
    'call_mcp_tool', 'call_mcp_tool_v2', 'call_with_retry', 'parse_mcp_response',
    'generate_upload_url', 'resolve_and_enrich_rows',
    'group_entities_by_trait', 'calculate_trait_lift',
    'geocode_location', 'entity_find', 'entity_enrich',
    'trait_search', 'entity_find_by_expression',
    # OpenAI
    'openai_client', 'discover_columns_with_llm', 'generate_market_context_llm',
    'generate_trait_insight', 'extract_icp_signals', 'organize_traits_for_prompt',
    'generate_personas_from_traits', 'validate_persona_hashes',
    # Enrichment
    'calculate_percentages', 'calculate_percentages_with_others',
    'parse_generation_to_age_range', 'categorize_age',
    'extract_enriched_insights_from_csv',
    # Stadium
    'calculate_stadium_distances',
    # Scoring
    'score_lead_against_persona', 'score_leads_against_personas', 'calculate_persona_overlap',
]
