"""
MCP (External Data API) Client Functions
Handles API calls to the External Data MCP service (V1 + V2)
"""
import json
import logging
import time
import requests
from typing import Dict, Any, Optional, List
from core.config import EXTERNAL_API_URL, EXTERNAL_API_URL_V2, EXTERNAL_API_KEY, ENRICH_DOMAINS

logger = logging.getLogger(__name__)

# Retry configuration
MAX_RETRIES = 1
RETRY_BACKOFF_SECONDS = 3
RETRYABLE_STATUS_CODES = {502, 503, 504, 429}


def parse_mcp_response(response):
    """Parse MCP API response and extract result data"""
    try:
        if response.status_code != 200:
            logger.error(f"MCP API Error: HTTP {response.status_code} — {response.text[:500]}")
            return None
        
        decoded = response.content.decode("utf-8").strip()
        if not decoded:
            logger.error("MCP API Error: Received empty response body")
            return None
        
        chunks = [c.strip() for c in decoded.split("data:") if c.strip()]
        for chunk in reversed(chunks):
            try:
                outer_json = json.loads(chunk)
                result = outer_json.get("result", {})
                content = result.get("content", [])
                if content and "text" in content[0]:
                    inner_text = content[0]["text"]
                    try:
                        return json.loads(inner_text)
                    except json.JSONDecodeError:
                        return inner_text
                elif result:
                    return result
            except json.JSONDecodeError:
                continue
        
        logger.warning(
            "MCP API: Could not parse any JSON chunk from response "
            "(chunks=%s, first_300=%r)",
            len(chunks),
            decoded if decoded else "",
        )
        return None
    except Exception as e:
        logger.error(f"MCP response parse error: {e}")
        return None


def _get_headers():
    """Build standard auth headers for External Data API."""
    return {
        "Authorization": f"Basic {EXTERNAL_API_KEY}",
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
    }


def call_with_retry(url: str, payload: dict, timeout: int, tool_name: str) -> Any:
    """Execute an MCP API call with retry logic for transient errors.
    
    Retries once on timeout, connection errors, or 502/503/504/429 responses.
    """
    last_error = None
    for attempt in range(1 + MAX_RETRIES):
        try:
            arg_keys = list(payload.get("params", {}).get("arguments", {}).keys())
            logger.debug("[%s] → request arg_keys=%s", tool_name, arg_keys)
            response = requests.post(
                url, headers=_get_headers(), json=payload, timeout=timeout
            )
            
            # Retry on transient HTTP errors
            if response.status_code in RETRYABLE_STATUS_CODES and attempt < MAX_RETRIES:
                logger.warning(
                    f"[{tool_name}] HTTP {response.status_code} (attempt {attempt + 1}) "
                    f"— retrying in {RETRY_BACKOFF_SECONDS}s..."
                )
                time.sleep(RETRY_BACKOFF_SECONDS)
                continue

            result = parse_mcp_response(response)
            if logger.isEnabledFor(logging.DEBUG):
                if isinstance(result, dict):
                    logger.debug("[%s] ← response keys=%s", tool_name, list(result.keys()))
                elif result is None:
                    logger.debug("[%s] ← response=None (HTTP %s)", tool_name, response.status_code)
                else:
                    logger.debug("[%s] ← response type=%s", tool_name, type(result).__name__)
            return result
            
        except requests.Timeout as e:
            last_error = e
            if attempt < MAX_RETRIES:
                logger.warning(
                    f"[{tool_name}] Timeout after {timeout}s (attempt {attempt + 1}) "
                    f"— retrying in {RETRY_BACKOFF_SECONDS}s..."
                )
                time.sleep(RETRY_BACKOFF_SECONDS)
            else:
                logger.error(f"[{tool_name}] Timeout after {timeout}s — all retries exhausted")
                
        except requests.ConnectionError as e:
            last_error = e
            if attempt < MAX_RETRIES:
                logger.warning(
                    f"[{tool_name}] Connection error (attempt {attempt + 1}) "
                    f"— retrying in {RETRY_BACKOFF_SECONDS}s..."
                )
                time.sleep(RETRY_BACKOFF_SECONDS)
            else:
                logger.error(f"[{tool_name}] Connection error — all retries exhausted: {e}")
                
        except Exception as e:
            last_error = e
            logger.error(f"[{tool_name}] Unexpected error: {type(e).__name__}: {e}")
            break  # Don't retry on unexpected errors
    
    return None


def call_mcp_tool(name: str, arguments: Dict[str, Any], timeout: int = 300) -> Any:
    """Call an MCP tool via V1 API endpoint."""
    payload = {
        "jsonrpc": "2.0",
        "method": "tools/call",
        "params": {"name": name, "arguments": arguments},
        "id": 1,
    }
    return call_with_retry(EXTERNAL_API_URL, payload, timeout, f"v1/{name}")


def call_mcp_tool_v2(name: str, arguments: Dict[str, Any], timeout: int = 300) -> Any:
    """Call an MCP tool via V2 API endpoint (api.externaldata.xyz/v2/mcp)."""
    payload = {
        "jsonrpc": "2.0",
        "method": "tools/call",
        "params": {"name": name, "arguments": arguments},
        "id": 1,
    }
    return call_with_retry(EXTERNAL_API_URL_V2, payload, timeout, f"v2/{name}")


# ═══════════════════════════════════════════════════════
# V2 API Wrapper Functions
# ═══════════════════════════════════════════════════════

def generate_upload_url(market_context: str, filename: str, timeout: int = 30) -> Optional[Dict]:
    """Get a pre-signed S3 URL to upload a customer CSV for V2 pipeline."""
    return call_mcp_tool_v2(
        "generate_upload_url",
        {"market_context": market_context, "filename": filename},
        timeout=timeout,
    )


def resolve_and_enrich_rows(
    csv_resource_uri: str,
    workflow_id: str,
    email_col: str = "EMAIL",
    phone_col: str = "PHONE",
    domains: Optional[List[str]] = None,
    timeout: int = 1800,
) -> Optional[Dict]:
    """Resolve identities and enrich CSV rows in one V2 API call."""
    if domains is None:
        domains = ENRICH_DOMAINS
    arguments = {
        "entity_type": "person",
        "csv_resource_uri": csv_resource_uri,
        "email_columns": {"names": [email_col], "hash_type": "plaintext"},
        "phone_columns": {"names": [phone_col], "hash_type": "plaintext"},
        "domains": domains,
        "contact_types": ["email", "phone"],
        "include_score_breakdown": True,
        "min_score_threshold": 0.0,
        "include_unmatched": True,
        "workflow_id": workflow_id,
    }
    return call_mcp_tool_v2("resolve_and_enrich_rows", arguments, timeout=timeout)


def group_entities_by_trait(
    entity_ids: List[str],
    domains: List[str],
    workflow_id: str,
    entity_type: str = "person",
    timeout: int = 300,
) -> Optional[Dict]:
    """Aggregate trait frequencies across an audience."""
    return call_mcp_tool_v2(
        "group_entities_by_trait",
        {
            "entity_type": entity_type,
            "entity_ids": entity_ids,
            "domains": domains,
            "workflow_id": workflow_id,
        },
        timeout=timeout,
    )


def calculate_trait_lift(
    trait_freq_uri: str,
    workflow_id: str,
    entity_type: str = "person",
    top_n: int = 100,
    audience_size: Optional[int] = None,
    timeout: int = 120,
) -> Optional[Dict]:
    """Compare audience trait frequencies to world baseline."""
    args: Dict[str, Any] = {
        "entity_type": entity_type,
        "trait_frequencies_uri": trait_freq_uri,
        "top_n": top_n,
        "include_under_represented": True,
        "workflow_id": workflow_id,
    }
    if audience_size:
        args["audience_size"] = audience_size
    return call_mcp_tool_v2("calculate_trait_lift", args, timeout=timeout)


def geocode_location(
    location: str,
    provider: str = "google",
    workflow_id: Optional[str] = None,
    timeout: int = 60,
) -> Optional[Dict]:
    """Geocode a location string to geographic coordinates (lat/lng).

    Uses the V2 geocode_location MCP tool. Supports addresses, city names,
    landmarks, and other location descriptions.

    Args:
        location: Location string to geocode (min 1 character).
        provider: Geocoding provider (default 'google').
        workflow_id: Optional workflow session identifier (UUID).
        timeout: Request timeout in seconds.

    Returns:
        Dict with latitude, longitude, formatted_address, confidence, provider,
        tool_trace_id, workflow_id.  None on failure.
    """
    args: Dict[str, Any] = {"location": location}
    if provider != "google":
        args["provider"] = provider
    if workflow_id:
        args["workflow_id"] = workflow_id
    return call_mcp_tool_v2("geocode_location", args, timeout=timeout)


def entity_find(
    expression: Optional[str] = None,
    entity_type: str = "person",
    location: Optional[Dict[str, Any]] = None,
    identifier_types: Optional[List[str]] = None,
    audience_limit: Optional[int] = None,
    export_format: str = "none",
    workflow_id: Optional[str] = None,
    timeout: int = 300,
) -> Optional[Dict]:
    """Find entities matching trait criteria and/or location.

    Returns total count, sample records, and optional CSV/JSON export.
    Used to replace generate_audience — takes a persona reach expression
    directly and supports geospatial radius search.

    Args:
        expression: Boolean expression with trait IDs/hashes
                    (e.g. 'hash1 AND hash2 OR hash3').
                    Can be omitted for location-only queries.
        entity_type: 'person' or 'business' (default: 'person')
        location: Dict with latitude, longitude, radius, unit ('km' or 'miles').
                  If None, runs expression-only (no geo filter).
        identifier_types: List of identifier types to return
                          (e.g. ['email', 'phone', 'name', 'address']).
        audience_limit: Max entities to return (1 to 15,000,000).
        export_format: 'none', 'csv', 'json', or 'jsonl'.
        workflow_id: Workflow session identifier (required for pagination).
        timeout: Request timeout in seconds.

    Returns:
        Dict with total, returned_count, sample, export (if format != 'none'),
        has_more, next_offset, tool_trace_id, workflow_id.  None on failure.
    """
    args: Dict[str, Any] = {"entity_type": entity_type}
    if expression:
        args["expression"] = expression
    if location:
        args["location"] = location
    if identifier_types:
        args["identifier_types"] = identifier_types
    if audience_limit is not None:
        args["audience_limit"] = audience_limit
    if export_format != "none":
        args["format"] = export_format
    if workflow_id:
        args["workflow_id"] = workflow_id
    return call_mcp_tool_v2("entity_find", args, timeout=timeout)


def entity_enrich(
    entity_ids: List[str],
    entity_type: str = "person",
    domains: Optional[List[str]] = None,
    export_format: str = "none",
    workflow_id: Optional[str] = None,
    timeout: int = 300,
) -> Optional[Dict]:
    """Retrieve detailed entity profiles by entity IDs (V2 replacement for get_person).

    Returns profiles with metadata and domain data. Location filtering is
    handled upstream by entity_find — entity_enrich only needs IDs + domains.

    Args:
        entity_ids: List of entity IDs to enrich (max 1000 per call).
        entity_type: 'person' or 'business' (default: 'person').
                     Business entities reject person-only domains — use
                     BUSINESS_ENRICH_DOMAINS from config for business calls.
        domains: Domain fields to include. Defaults to ENRICH_DOMAINS (person)
                 or BUSINESS_ENRICH_DOMAINS (business) based on entity_type.
        export_format: 'none', 'csv', 'json', or 'jsonl'.
        workflow_id: Optional workflow session identifier (UUID).
        timeout: Request timeout in seconds.

    Returns:
        Dict with profiles (array of entity profiles), export (if format != 'none'),
        tool_trace_id, workflow_id.  None on failure.
    """
    if domains is None:
        from core.config import BUSINESS_ENRICH_DOMAINS
        domains = BUSINESS_ENRICH_DOMAINS if entity_type == "business" else ENRICH_DOMAINS
    args: Dict[str, Any] = {
        "entity_type": entity_type,
        "entity_ids": entity_ids,
        "domains": domains,
    }
    if export_format != "none":
        args["format"] = export_format
    if workflow_id:
        args["workflow_id"] = workflow_id

    # DIAG: log entity_enrich request shape (mirrors entity_find logging).
    # Helps debug "0 profiles returned" / silent enrichment failures.
    try:
        logger.info(
            "entity_enrich → External request: entity_ids_count=%s sample_ids=%s domains=%s format=%s workflow_id=%s",
            len(entity_ids) if isinstance(entity_ids, list) else "n/a",
            (entity_ids[:3] if isinstance(entity_ids, list) else None),
            domains,
            args.get("format", "none"),
            args.get("workflow_id"),
        )
    except Exception:
        pass

    result = call_mcp_tool_v2("entity_enrich", args, timeout=timeout)

    # DIAG: log response shape so we can tell empty-vs-error-vs-shape-mismatch.
    try:
        if result is None:
            logger.error("entity_enrich ← External response: None (transport/parse failure)")
        elif isinstance(result, str):
            logger.error("entity_enrich ← External response: STRING (likely error msg) %r", result[:300])
        elif isinstance(result, dict):
            profiles = result.get("profiles") if isinstance(result, dict) else None
            err = result.get("error") if isinstance(result, dict) else None
            first_profile_keys = None
            first_entity_id = None
            if isinstance(profiles, list) and profiles and isinstance(profiles[0], dict):
                first_profile_keys = list(profiles[0].keys())
                first_entity_id = profiles[0].get("entity_id")
            logger.info(
                "entity_enrich ← External response: keys=%s profiles_count=%s first_profile_keys=%s first_entity_id=%r error=%r trace_id=%r",
                list(result.keys()),
                (len(profiles) if isinstance(profiles, list) else type(profiles).__name__),
                first_profile_keys,
                first_entity_id,
                (str(err)[:200] if err else None),
                result.get("tool_trace_id"),
            )
        else:
            logger.error("entity_enrich ← External response: unexpected type=%s repr=%r",
                         type(result).__name__, repr(result)[:300])
    except Exception as log_err:
        logger.error("entity_enrich response-log error: %s", log_err)

    return result



def trait_search(
    query: str,
    entity_type: str = "person",
    limit: int = 10,
    domains: Optional[List[str]] = None,
    workflow_id: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """Semantic search for traits using a natural language query (V2).

    Uses vector embeddings to find traits that match the description.
    Each returned trait includes a trait_hash that can be used in
    entity_find_by_expression to build audience targeting expressions.

    Args:
        query: Natural language description (e.g. "people interested in soccer")
        entity_type: 'person' or 'business' (default: 'person')
        limit: Maximum traits to return (1-100, default 10)
        domains: Optional filter list. Available domains:
                 purchase, demographic, intent, interest, financial,
                 firmographic, affinity, content, employment,
                 household, lifestyle, political
        workflow_id: Optional workflow session identifier (UUID)

    Returns:
        Dict with:
          results: [{trait_id, trait_hash, name, value, domain,
                     size, prevalence, similarity_score}, ...]
          workflow_id: Workflow session identifier
          tool_trace_id: OpenTelemetry trace ID
        or None if the call failed.
    """
    args: Dict[str, Any] = {
        "entity_type": entity_type,
        "query": query,
        "limit": limit,
    }
    if domains:
        args["domains"] = domains
    if workflow_id:
        args["workflow_id"] = workflow_id

    return call_mcp_tool_v2("trait_search", args, timeout=60)


def entity_find_by_expression(
    expression: str,
    entity_type: str = "person",
    location: Optional[Dict[str, Any]] = None,
    identifier_types: Optional[List[str]] = None,
    audience_limit: Optional[int] = None,
    export_format: str = "csv",
    workflow_id: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """Find entities matching a boolean trait expression (V2).

    This is the audience-discovery variant of entity_find — it takes a
    boolean expression built from trait hashes (e.g. from trait_search)
    and returns matching entities with optional CSV/JSON export.

    Different from the contact-lookup entity_find() which resolves a
    single person by email/phone/name.

    Args:
        expression: Boolean expression of trait IDs or trait hashes.
                    Supports AND, OR, NOT, parentheses.
                    e.g. "hash1 OR hash2 AND NOT hash3"
        entity_type: 'person' or 'business' (default: 'person')
        location: Optional geo filter dict with:
                  latitude, longitude, radius, unit ('km' or 'miles')
        identifier_types: List of identifier types to include in export.
                          Options: 'phone', 'email', 'address', 'name', 'maid'
        audience_limit: Max entities to return (1-15,000,000, default 1,000,000)
        export_format: 'none', 'csv', 'json', 'jsonl' (default: 'csv')
        workflow_id: Optional workflow ID for deterministic ordering

    Returns:
        Dict with:
          total: Total entities matching criteria
          returned_count: Number of samples returned
          sample: [{entity_id, email, ...}, ...]
          export: {url, format, rows, size_bytes, expires_at}
                  (only when export_format != 'none')
          has_more: Whether more results exist
          workflow_id: Workflow session identifier
        or None if the call failed.
    """
    args: Dict[str, Any] = {
        "entity_type": entity_type,
        "expression": expression,
    }
    if location is not None:
        args["location"] = location
    if identifier_types is not None:
        args["identifier_types"] = identifier_types
    if audience_limit is not None:
        args["audience_limit"] = audience_limit
    if export_format != "none":
        args["format"] = export_format
    if workflow_id is not None:
        args["workflow_id"] = workflow_id

    logger.info(
        "entity_find_by_expression → External request: %s",
        json.dumps(args, default=str),
    )
    logger.info(
        "entity_find_by_expression → FULL expression (len=%s): %s",
        len(expression) if isinstance(expression, str) else 0,
        expression,
    )

    return call_mcp_tool_v2("entity_find", args, timeout=120)


def trait_get(
    entity_type: str,
    trait_hashes: Optional[List[str]] = None,
    domain: Optional[str] = None,
    trait_name: Optional[str] = None,
    trait_value: Optional[str] = None,
    analytics_depth: int = 5,
    workflow_id: Optional[str] = None,
    timeout: int = 60,
) -> Optional[Dict[str, Any]]:
    """Retrieve and validate trait details by hash(es) or domain+name+value (V2).

    Primary use: validate that stored cluster_hashes still exist in External's
    index for the given entity_type. Returns None or an error payload if a
    hash is invalid/missing (MCP error -32602 means wrong entity_type index).

    Provide exactly one identification strategy:
      - trait_hashes: list of 32-char hashes (up to 100 per call)
      - domain + trait_name + trait_value: deterministic name-based lookup

    Args:
        entity_type:     'person' or 'business'
        trait_hashes:    List of trait hashes to validate (max 100)
        domain:          Domain for name-based lookup
        trait_name:      Trait name for name-based lookup
        trait_value:     Trait value for name-based lookup
        analytics_depth: Number of predictors/discriminators (5-50, default 5)
        workflow_id:     Optional workflow session UUID
        timeout:         Request timeout in seconds

    Returns:
        Dict with 'trait' or 'traits' key containing validated trait details,
        or None on transport failure. Check for 'error' key to detect
        invalid hashes (MCP -32602).
    """
    args: Dict[str, Any] = {"entity_type": entity_type}
    if trait_hashes:
        args["trait_hashes"] = trait_hashes
    if domain:
        args["domain"] = domain
    if trait_name:
        args["trait_name"] = trait_name
    if trait_value:
        args["trait_value"] = trait_value
    if analytics_depth != 10:
        args["analytics_depth"] = analytics_depth
    if workflow_id:
        args["workflow_id"] = workflow_id

    logger.debug(
        "trait_get → entity_type=%s hashes_count=%s domain=%s",
        entity_type,
        len(trait_hashes) if trait_hashes else 0,
        domain,
    )
    return call_mcp_tool_v2("trait_get", args, timeout=timeout)
