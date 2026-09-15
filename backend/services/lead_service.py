"""
Lead Service
Business logic for lead generation and management
"""
import json
import logging
import os
import random
import re
from datetime import datetime
from io import StringIO
from typing import Dict, List, Optional, Any

import pandas as pd
import requests
from sqlalchemy.orm import Session

from core import ENRICH_DOMAINS, call_mcp_tool
from core.config import (
    LEAD_SOURCE_UPLOADED, LEAD_SOURCE_GENERATED,
    BUSINESS_ENRICH_DOMAINS, BUSINESS_IDENTIFIER_TYPES, PERSON_IDENTIFIER_TYPES,
)
from core.mcp_client import entity_find_by_expression, entity_enrich, trait_search
from services.entity_type_detection import classify_persona_entity_type
from core.processing import sanitize_nan, clean_json
from crud import leads as leads_crud
from crud import icps
from crud.data_sources import get_data_source_id_by_name, get_data_source_by_name
from database import Lead, DataSource

logger = logging.getLogger(__name__)


# ── Persona-match scoring helpers (used by generate_leads_for_persona) ───────
#
# Scoring model (absolute, in [85.01, 99.99]):
#   score(lead) = 85.01 + (matched_traits / total_traits) * (99.99 - 85.01)
#
# "Matched" means: the trait's human-readable `value` string
# (e.g. "Sports & Fitness>Soccer>Youth Soccer") appears anywhere inside the
# lead's full enrichment profile (JSON-serialized and lowercased).
#
# NOTE on cluster_hash: the 32-char cluster_hash on each key_trait is ONLY used
# server-side by External's audience builder (entity_find_by_expression). It never
# appears in the enrichment response, so hash-based matching would always
# return 0. We match on `value` strings instead — they are long and specific
# (">"-delimited paths) so accidental substring collisions are effectively
# impossible.
_VALID_STRATEGIES = ("reach", "balanced", "precision")
_CLUSTER_HASH_RE = re.compile(r"[0-9a-f]{32}")
_SCORE_MIN = 85.01
_SCORE_MAX = 99.99

# Discover-leads score band. These leads come from a free-form natural-language
# query via trait_search → entity_find, not from a curated persona, so we give
# them a randomized score in a lower band than /new_leads (_SCORE_MIN..MAX).
# Range is inclusive on both ends; values are rounded to 2 decimals.
_DISCOVER_SCORE_MIN = 80.00
_DISCOVER_SCORE_MAX = 86.00


def _expression_hashes(expression: Optional[str]) -> List[str]:
    """Extract every 32-char cluster_hash referenced in a boolean expression.

    Used purely for logging/observability — scoring does not depend on this.
    """
    if not expression:
        return []
    return _CLUSTER_HASH_RE.findall(expression)


def _count_persona_matches(full_profile: Any, persona: Dict[str, Any]) -> int:
    """Count how many of the persona's `key_traits[].value` strings appear in
    the lead's full enrichment profile.

    Matches are substring-based against a single lowercased JSON dump of the
    entire profile, so trait values that surface anywhere (intent.topics,
    interest.*, affinity.*, etc.) all get credit.
    """
    traits = (persona or {}).get("key_traits") or []
    if not traits or not full_profile:
        return 0
    try:
        haystack = json.dumps(full_profile, default=str).lower()
    except Exception:
        haystack = str(full_profile).lower()
    matched = 0
    for t in traits:
        value = (t.get("value") or "").strip().lower()
        if value and value in haystack:
            matched += 1
    return matched


def _assign_absolute_scores(counts: List[int], total_traits: int) -> List[float]:
    """Map per-lead match counts → scores in [85.01, 99.99].

    Absolute (not relative to the batch):
        ratio = matches / total_traits   (0.0 if persona has no traits)
        score = 85.01 + ratio * (99.99 - 85.01)

    So a lead matching every key trait scores ~99.99, none → 85.01.
    """
    if not counts:
        return []
    if total_traits <= 0:
        return [_SCORE_MIN for _ in counts]
    span = _SCORE_MAX - _SCORE_MIN
    return [
        round(_SCORE_MIN + min(n, total_traits) / total_traits * span, 2)
        for n in counts
    ]




def get_unified_leads(
    db: Session,
    category: Optional[str] = None,
    limit: int = 100,
    cursor_id: Optional[int] = None,
    data_source: Optional[str] = None,
    contacted: Optional[bool] = None,
    deleted: Optional[bool] = None,
    pipeline_run_id: Optional[str] = None,
    lead_source: Optional[str] = None,
    entity_type: Optional[str] = None,
    # ── Location filters ──────────────────────────────────────────────────
    zip_code: Optional[str] = None,
    cbsa: Optional[int] = None,
    city: Optional[str] = None,
    state: Optional[str] = None,
    county: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Get leads from the unified leads table.

    All leads (uploaded + AI-generated) live in a single 'leads' table now,
    distinguished by lead_source column. No "combining" required.

    Args:
        db: Database session
        category: Filter by category
        limit: Maximum records
        cursor_id: Pagination cursor (id > cursor_id)
        data_source: Data source name filter (resolved to data_source_id)
        contacted: Contact status filter
        deleted: Deletion status filter
        pipeline_run_id: Pipeline run filter
        lead_source: 'uploaded' or 'Audience AI' (optional)
        zip_code: ZIP code filter (e.g. '78520' or '78520-1518')
        cbsa: CBSA code filter (e.g. 15180)
        city: City name filter (e.g. 'Brownsville')
        state: 2-letter state code filter (e.g. 'TX')
        county: County name filter (e.g. 'Cameron')

    Returns:
        Dict with leads list and metadata
    """
    # J-1 FIX: Resolve data_source name → ID, then call the existing get_leads()
    # (No "combined" function needed — it's ONE table now)
    data_source_id = get_data_source_id_by_name(db, data_source) if data_source else None

    lead_list = leads_crud.get_leads(
        db=db,
        data_source_id=data_source_id,
        category=category,
        lead_source=lead_source,
        is_contacted=contacted,
        is_deleted=deleted,
        entity_type=entity_type,
        pipeline_run_id=pipeline_run_id,
        limit=limit,
        skip=cursor_id or 0,  # cursor_id used as offset for simplicity
        zip_code=zip_code,
        cbsa=cbsa,
        city=city,
        state=state,
        county=county,
    )

    # Serialize Lead ORM objects to dicts for the response
    serialized = []
    for lead in lead_list:
        # Extract location fields from the first address in the address array
        addr_list = lead.address if isinstance(lead.address, list) else []
        primary_addr = addr_list[0] if addr_list and isinstance(addr_list[0], dict) else {}

        serialized.append({
            "id": lead.id,
            "lead_source": lead.lead_source,
            "person_id": lead.person_id,
            "first_name": lead.first_name,
            "last_name": lead.last_name,
            "email": lead.email,
            "phone": lead.phone,
            "phone1": lead.phone1,
            "phone2": lead.phone2,
            "phone3": lead.phone3,
            "email1": lead.email1,
            "email2": lead.email2,
            "email3": lead.email3,
            "company_name": lead.company_name,
            "title": lead.title,
            "category": lead.category,
            "persona": lead.persona,
            "best_segment_score": lead.best_segment_score,
            "all_segment_scores": lead.all_segment_scores,
            "messaging_flow": lead.messaging_flow,
            "description": lead.description,
            "is_contacted": lead.is_contacted,
            "is_deleted": lead.is_deleted,
            "data_source_id": lead.data_source_id,
            "pipeline_run_id": lead.pipeline_run_id,
            "created_at": lead.created_at.isoformat() if lead.created_at else None,
            # ── Location (extracted from address[0]) ──────────────────────
            "city":   primary_addr.get("city"),
            "state":  primary_addr.get("state"),
            "county": primary_addr.get("county"),
            "zip":    primary_addr.get("zip"),
            "cbsa":   primary_addr.get("cbsa"),
            # ── Entity type discriminator ──────────────────────────────────
            "entity_type": getattr(lead, "entity_type", "person") or "person",
            # ── Person enrichment blobs (null for business leads) ──────────
            "demographic":  lead.demographic,
            "financial":    lead.financial,
            "household":    lead.household,
            "lifestyle":    lead.lifestyle,
            "political":    lead.political,
            "purchase":     lead.purchase,
            "interest":     lead.interest,
            "content":      lead.content,
            "intent":       lead.intent,
            "affinity":     lead.affinity,
            "employment":   lead.employment,
            "name":         lead.name,
            # "full_profile": lead.full_profile,
            # ── Business enrichment blobs (null for person leads) ──────────
            "website":      getattr(lead, "website", None),
            "social":       getattr(lead, "social", None),
            "about":        getattr(lead, "about", None),
            "appstore":     getattr(lead, "appstore", None),
            "digital":      getattr(lead, "digital", None),
            "funding":      getattr(lead, "funding", None),
            "hiring":       getattr(lead, "hiring", None),
            "industry":     getattr(lead, "industry", None),
            "techstack":    getattr(lead, "techstack", None),
        })

    # ── Enrich leads with messaging from ICP templates ────────────────────
    # For leads whose messaging_flow is empty, fill it from the ICP template's
    # messaging_recommendations_data (keyed by persona name). This lets the
    # frontend render message_flow / purchase_motivations / likely_objections
    # without any frontend changes — it already reads prospect.messaging_flow.
    try:
        _messaging_cache: Dict[tuple, Any] = {}  # (ds_id, category) → messaging_recommendations_data dict

        for lead_dict in serialized:
            # Skip leads that already have messaging_flow from lead scoring
            if lead_dict.get("messaging_flow"):
                continue

            ds_id = lead_dict.get("data_source_id")
            cat = lead_dict.get("category")
            persona_name = lead_dict.get("persona")

            if not ds_id or not cat:
                continue

            cache_key = (ds_id, cat)
            if cache_key not in _messaging_cache:
                icp = icps.get_icp_by_category(db, ds_id, cat)
                _messaging_cache[cache_key] = (
                    icp.messaging_recommendations_data
                    if icp and icp.messaging_recommendations_data
                    else None
                )

            messaging_data = _messaging_cache[cache_key]

            if not messaging_data or not isinstance(messaging_data, dict):
                continue

            # Try exact persona match first
            persona_messaging = messaging_data.get(persona_name) if persona_name else None

            # Fallback: try case-insensitive match
            if not persona_messaging and persona_name:
                for key in messaging_data:
                    if isinstance(messaging_data[key], dict) and key.strip().lower() == persona_name.strip().lower():
                        persona_messaging = messaging_data[key]
                        break

            # Fallback: first persona that has a message_flow
            if not persona_messaging:
                for key in messaging_data:
                    if isinstance(messaging_data[key], dict) and "message_flow" in messaging_data[key]:
                        persona_messaging = messaging_data[key]
                        break

            if persona_messaging:
                lead_dict["messaging_flow"] = persona_messaging

    except Exception as msg_err:
        logger.warning(f"Non-fatal: could not enrich leads with messaging: {msg_err}")

    return {
        "leads": serialized,
        "count": len(serialized),
        "filters": {
            "category": category,
            "data_source": data_source,
            "contacted": contacted,
            "deleted": deleted,
            "lead_source": lead_source,
        }
    }


def update_lead_status(
    db: Session,
    lead_id,  # int (new unified schema — plain integer, no prefixes)
    is_contacted: Optional[bool] = None,
    is_deleted: Optional[bool] = None,
    data_source: Optional[str] = None
) -> Optional[Dict[str, Any]]:
    """
    Update status of a single lead.

    J-2 FIX: The old code called update_lead_status_unified() with prefixed string IDs
    like "prospect_123" / "newlead_456". In the new schema there is only one leads table
    so we just call leads.update_lead_status() with a plain integer ID.

    For backwards compatibility the function also accepts string IDs (it will strip the
    prefix before converting to int).
    """
    # Handle legacy prefixed IDs (e.g. "prospect_123", "newlead_456")
    if isinstance(lead_id, str):
        lead_id = re.sub(r'^(prospect_|newlead_)', '', lead_id)
        try:
            lead_id = int(lead_id)
        except ValueError:
            return None

    updated = leads_crud.update_lead_status(db, lead_id, is_contacted, is_deleted)
    if updated:
        return {
            "id": updated.id,
            "lead_source": updated.lead_source,
            "is_contacted": updated.is_contacted,
            "is_deleted": updated.is_deleted,
        }
    return None


def bulk_update_leads(
    db: Session,
    lead_ids: List,
    is_contacted: Optional[bool] = None,
    is_deleted: Optional[bool] = None,
    data_source: Optional[str] = None
) -> Dict[str, Any]:
    """
    Update multiple leads in bulk.

    J-2 FIX: Calls leads.bulk_update_leads_status() (the correct new function name)
    instead of the non-existent update_lead_status_unified().
    """
    # Normalise all IDs to plain ints (strip legacy prefixes if present)
    int_ids = []
    for lid in lead_ids:
        if isinstance(lid, str):
            lid = re.sub(r'^(prospect_|newlead_)', '', lid)
            try:
                lid = int(lid)
            except ValueError:
                continue
        int_ids.append(lid)

    if not int_ids:
        return {"updated": 0, "failed": len(lead_ids), "failed_ids": lead_ids}

    updated_count = leads_crud.bulk_update_leads_status(
        db=db,
        lead_ids=int_ids,
        is_contacted=is_contacted,
        is_deleted=is_deleted,
    )

    return {
        "updated": updated_count,
        "failed": len(lead_ids) - updated_count,
        "failed_ids": []
    }


def get_lead_statistics(
    db: Session,
    data_source: Optional[str] = None,
    pipeline_run_id: Optional[str] = None
) -> Dict[str, Any]:
    """
    Get lead statistics and counts.

    J-3 FIX: The old code passed data_source (str) directly to get_leads_count_by_category()
    which takes data_source_id (int). Now we resolve the name to an ID first.
    """
    # Resolve data_source name → FK id
    data_source_id = get_data_source_id_by_name(db, data_source) if data_source else None

    category_counts = leads_crud.get_lead_count_by_category(
        db=db,
        data_source_id=data_source_id,
    )

    total_leads = sum(category_counts.values())

    return {
        "total_leads": total_leads,
        "by_category": category_counts,
        "data_source": data_source,
        "categories_count": len(category_counts),
    }


def generate_leads_for_persona(
    db: Session,
    category: str,
    persona_name: str,
    data_source: str,
    count: int = 50,
    pipeline_run_id: Optional[str] = None,
    strategy: str = "reach",
) -> Dict[str, Any]:
    """
    Generate new leads for a specific persona using the MCP audience workflow.

    Pipeline (STEP 1–7, see inline logs):
        1. Resolve data_source name → id
        2. Load ICP + locate target persona
        3. Call generate_audience (or entity_find_by_expression for AI-ICPs)
        4. Download audience CSV
        5. Dedup against existing leads
        6. Batch enrich (get_person / entity_enrich)
        7. Score (relative 85.01–99.99 based on how many expression hashes each
           lead matches) + insert

    Args:
        db: Database session
        category: Category name
        persona_name: Persona to generate for
        data_source: Data source name
        count: Number of leads to generate (audience_limit)
        pipeline_run_id: Pipeline run identifier
        strategy: Expression strategy — "reach" (default), "balanced", or "precision".
                  Invalid values fall back to "reach".

    Returns:
        Generation results
    """
    if strategy not in _VALID_STRATEGIES:
        logger.warning("[/new_leads] invalid strategy=%r, defaulting to 'reach'", strategy)
        strategy = "reach"

    logger.info(
        "[/new_leads] START category=%r persona=%r data_source=%r count=%s strategy=%s",
        category, persona_name, data_source, count, strategy,
    )

    # ── STEP 1/7: Resolve data source name → FK id ────────────────────────────
    data_source_id = get_data_source_id_by_name(db, data_source)
    if not data_source_id:
        logger.error("[/new_leads] STEP 1/7 data source not found: %r", data_source)
        return {"error": f"Data source '{data_source}' not found", "generated": 0}
    logger.info("[/new_leads] STEP 1/7 data_source_id=%s", data_source_id)

    # ── STEP 2/7: Load ICP + locate target persona ────────────────────────────
    icp = icps.get_icp_by_category(db, data_source_id, category, pipeline_run_id)
    if not icp:
        logger.error("[/new_leads] STEP 2/7 no ICP for category=%r data_source=%r", category, data_source)
        return {"error": f"No ICP template found for category '{category}'", "generated": 0}

    csv_key = os.path.basename(icp.csv_key) if icp.csv_key else None
    stored_personas = icp.personas or []

    if not stored_personas:
        logger.error("[/new_leads] STEP 2/7 no personas in ICP for category=%r", category)
        return {"error": f"No personas found in ICP template for '{category}'", "generated": 0}

    # Patch cluster_hash for any traits that are missing it (backwards compat)
    for p in stored_personas:
        for trait in (p.get("key_traits") or []):
            if "cluster_hash" not in trait and "cluster_id" in trait:
                trait["cluster_hash"] = str(trait["cluster_id"])

    # Find the target persona
    target_persona_index = 0
    target_persona_name = "Unknown"
    target_persona = None
    for i, p in enumerate(stored_personas):
        if p.get("name", "").strip().lower() == persona_name.strip().lower():
            target_persona_index = i
            target_persona_name = p.get("name")
            target_persona = p
            break

    if target_persona is None:
        logger.error(
            "[/new_leads] STEP 2/7 persona %r not found in category %r. Available: %s",
            persona_name, category,
            [p.get("name") for p in stored_personas],
        )
        return {
            "error": f"Persona '{persona_name}' not found in category '{category}'",
            "generated": 0,
        }

    # ── STEP 2b/7: Detect entity_type (cached after first call per persona) ──
    # classify_persona_entity_type() mutates target_persona in-place if it
    # repairs stale hashes or caches entity_type for the first time.
    detected_entity_type = classify_persona_entity_type(
        persona=target_persona,
        icp=icp,
        db=db,
    )
    identifier_types = (
        BUSINESS_IDENTIFIER_TYPES if detected_entity_type == "business"
        else PERSON_IDENTIFIER_TYPES
    )
    enrich_domains = (
        BUSINESS_ENRICH_DOMAINS if detected_entity_type == "business"
        else ENRICH_DOMAINS
    )
    is_business = detected_entity_type == "business"
    logger.info(
        "[/new_leads] STEP 2b/7 entity_type=%s identifier_types=%s enrich_domains_count=%s",
        detected_entity_type, identifier_types, len(enrich_domains),
    )

    # Re-read expressions after possible repair by classify step
    # Select expression based on strategy; fall back to 'reach' if requested one is missing.
    expressions = target_persona.get("expressions") or {}
    target_persona_expression = expressions.get(strategy) or expressions.get("reach")

    logger.info(
        "[/new_leads] STEP 2/7 persona=%r idx=%s strategy=%s expression=%s csv_key=%r",
        target_persona_name, target_persona_index, strategy,
        "yes" if target_persona_expression else "none",
        csv_key,
    )


    # Geo filter shared by both code paths
    geo_filter_v1: Optional[Dict[str, Any]] = None   # for generate_audience (v1)
    geo_filter_v2: Optional[Dict[str, Any]] = None   # for entity_find_by_expression (v2)
    try:
        ds_rec = db.query(DataSource).filter(DataSource.id == data_source_id).first()
        if (ds_rec
                and ds_rec.geo_latitude is not None
                and ds_rec.geo_longitude is not None
                and ds_rec.geo_radius_miles is not None):
            geo_filter_v1 = {
                "latitude": ds_rec.geo_latitude,
                "longitude": ds_rec.geo_longitude,
                "radius_miles": ds_rec.geo_radius_miles,
            }
            geo_filter_v2 = {
                "latitude": ds_rec.geo_latitude,
                "longitude": ds_rec.geo_longitude,
                "radius": ds_rec.geo_radius_miles,
                "unit": "miles",
            }
            logger.info(
                "[/new_leads] geo filter lat=%s lon=%s radius=%smi",
                ds_rec.geo_latitude, ds_rec.geo_longitude, ds_rec.geo_radius_miles,
            )
    except Exception as geo_err:
        logger.debug("[/new_leads] geo lookup non-fatal: %s", geo_err)

    # ── STEP 3/7: Fetch audience (branch on ICP type) ─────────────────────────
    # AI-generated ICPs have no csv_key → use entity_find_by_expression.
    # Pipeline-derived ICPs have a csv_key → use generate_audience (v1).
    segment_df: Optional[pd.DataFrame] = None
    sample_rows: List[Dict[str, Any]] = []

    if not csv_key:
        if not target_persona_expression:
            logger.error(
                "[/new_leads] STEP 3/7 AI-ICP persona has no expression for strategy=%s or 'reach'",
                strategy,
            )
            return {
                "error": (
                    f"Persona '{persona_name}' has no stored trait expression and no csv_key — "
                    f"cannot generate leads for an AI-generated ICP without expressions."
                ),
                "generated": 0,
            }

        # ── Strategy waterfall: precision → balanced → reach ─────────────────
        # Try the tightest expression first; fall back only when External returns
        # total_matched == 0.  If External rejects hashes (stale cache), force-
        # revalidate once and retry the current strategy before falling back.
        _STRATEGY_WATERFALL = ("precision", "balanced", "reach")
        find_result = None
        used_strategy = None
        _revalidated = False

        for _wf_strategy in _STRATEGY_WATERFALL:
            _wf_expressions = target_persona.get("expressions") or {}
            _wf_expr = _wf_expressions.get(_wf_strategy)
            if not _wf_expr:
                logger.info(
                    "[/new_leads] STEP 3/7 strategy=%s has no expression — skipping",
                    _wf_strategy,
                )
                continue

            for _attempt in range(2):
                logger.info(
                    "[/new_leads] STEP 3/7 entity_find_by_expression strategy=%s "
                    "expr_hashes=%s limit=%s attempt=%s",
                    _wf_strategy, len(_expression_hashes(_wf_expr)), count, _attempt + 1,
                )
                find_result = entity_find_by_expression(
                    expression=_wf_expr,
                    entity_type=detected_entity_type,
                    location=geo_filter_v2,
                    identifier_types=identifier_types,
                    audience_limit=count,
                    export_format="csv",
                    workflow_id=icp.workflow_id or None,
                )

                if find_result and isinstance(find_result, dict):
                    break  # valid response (total may still be 0)

                _err_str = str(find_result) if find_result else ""
                logger.error(
                    "[/new_leads] STEP 3/7 entity_find_by_expression failed (type=%s): %r",
                    type(find_result).__name__, _err_str[:300],
                )

                # Stale-hash error → force-revalidate once, then retry current strategy
                if _attempt == 0 and "Unknown cluster hash" in _err_str and not _revalidated:
                    logger.warning(
                        "[/new_leads] STEP 3/7 stale cached expressions detected — "
                        "force-revalidating persona=%r",
                        persona_name,
                    )
                    classify_persona_entity_type(
                        persona=target_persona, icp=icp, db=db, force_revalidate=True,
                    )
                    _revalidated = True
                    _wf_expressions = target_persona.get("expressions") or {}
                    _wf_expr = _wf_expressions.get(_wf_strategy)
                    if _wf_expr:
                        continue  # retry current strategy with repaired expressions
                # Non-retryable error — abort entire waterfall
                return {
                    "error": f"entity_find_by_expression failed for persona '{persona_name}': {find_result}",
                    "generated": 0,
                }

            # Did this strategy return a non-empty audience?
            if find_result and isinstance(find_result, dict) and find_result.get("total", 0) > 0:
                used_strategy = _wf_strategy
                logger.info(
                    "[/new_leads] STEP 3/7 strategy=%s selected total=%s",
                    _wf_strategy, find_result.get("total"),
                )
                break  # stop waterfall — use this result
            else:
                logger.info(
                    "[/new_leads] STEP 3/7 strategy=%s returned total=0 — trying next strategy",
                    _wf_strategy,
                )

        if not find_result or not isinstance(find_result, dict):
            return {
                "error": f"entity_find_by_expression failed for persona '{persona_name}': {find_result}",
                "generated": 0,
            }

        total_matched = find_result.get("total", 0)
        export_info = find_result.get("export") or {}
        download_url = (
            export_info.get("url") or export_info.get("download_url")
            if isinstance(export_info, dict) else None
        )
        sample_entities = find_result.get("sample") or []
        logger.info(
            "[/new_leads] STEP 3/7 total_matched=%s sample=%s url=%s",
            total_matched, len(sample_entities),
            (download_url[:80] + "…") if download_url else "none",
        )

        # ── STEP 4/7: Download audience CSV (or fall back to inline sample) ────
        if download_url:
            try:
                resp = requests.get(download_url, timeout=120)
                if resp.status_code != 200:
                    logger.error(
                        "[/new_leads] STEP 4/7 CSV download HTTP %s url=%s",
                        resp.status_code, (download_url[:80] + "…"),
                    )
                    return {"error": f"Audience CSV download failed: HTTP {resp.status_code}", "generated": 0}
                segment_df = pd.read_csv(StringIO(resp.text))
                logger.info(
                    "[/new_leads] STEP 4/7 CSV rows=%s bytes=%s cols=%s",
                    len(segment_df), len(resp.content), list(segment_df.columns),
                )
            except Exception as csv_err:
                logger.error("[/new_leads] STEP 4/7 CSV parse error: %s", csv_err)
                return {"error": f"Audience CSV parse error: {csv_err}", "generated": 0}
        elif sample_entities:
            logger.info("[/new_leads] STEP 4/7 using inline sample rows=%s", len(sample_entities))
            sample_rows = sample_entities
        else:
            logger.error(
                "[/new_leads] STEP 4/7 no export URL or sample returned (total=%s)",
                total_matched,
            )
            return {
                "error": f"entity_find matched {total_matched} entities but returned no sample or export URL for persona '{persona_name}'",
                "generated": 0,
            }

    else:
        # Pipeline-derived ICP path: generate_audience (v1 MCP)
        audience_args = {
            "csv_key": csv_key,
            "personas": stored_personas,
            "market_context": {"base_context": f"Audience that will prefer buying for {category}"},
            "persona_index": target_persona_index,
            "strategy": strategy,
            "custom_expression": target_persona_expression,
            "audience_limit": count,
            "identifier_types": ["email", "phone", "name"],
        }
        if geo_filter_v1:
            audience_args["geo_filter"] = geo_filter_v1

        logger.info(
            "[/new_leads] STEP 3/7 generate_audience csv_key=%r strategy=%s limit=%s",
            csv_key, strategy, count,
        )
        audience_response = call_mcp_tool("generate_audience", audience_args)
        logger.info(
            "[/new_leads] STEP 3/7 response keys=%s has_url=%s",
            list(audience_response.keys()) if isinstance(audience_response, dict) else type(audience_response).__name__,
            bool(isinstance(audience_response, dict) and audience_response.get("audience_download_url")),
        )

        if not audience_response or "audience_download_url" not in audience_response:
            logger.error(
                "[/new_leads] STEP 3/7 generate_audience failed: %r",
                str(audience_response)[:300],
            )
            return {"error": f"Audience generation failed: {audience_response}", "generated": 0}

        download_url = audience_response["audience_download_url"]
        logger.info("[/new_leads] STEP 4/7 downloading audience CSV url=%s", download_url[:80] + "…")
        try:
            r = requests.get(download_url, timeout=120)
            if r.status_code != 200:
                logger.error(
                    "[/new_leads] STEP 4/7 CSV download HTTP %s url=%s",
                    r.status_code, (download_url[:80] + "…"),
                )
                return {"error": f"Audience CSV download failed: HTTP {r.status_code}", "generated": 0}
            segment_df = pd.read_csv(StringIO(r.text))
            logger.info(
                "[/new_leads] STEP 4/7 CSV rows=%s bytes=%s cols=%s",
                len(segment_df), len(r.content), list(segment_df.columns),
            )
        except Exception as e:
            logger.error("[/new_leads] STEP 4/7 CSV parse error: %s", e)
            return {"error": f"Audience CSV parse error: {e}", "generated": 0}

    # ── STEP 5/7: Dedup against existing leads ────────────────────────────────
    rows_to_process: List[tuple] = []   # (person_id, row_dict_or_series)
    if segment_df is not None:
        pid_col = next(
            (c for c in ["person_id", "entity_id", "PERSON_ID", "ENTITY_ID"] if c in segment_df.columns),
            None,
        )
        if not pid_col:
            logger.error(
                "[/new_leads] STEP 5/7 audience CSV missing entity_id/person_id column. cols=%s",
                list(segment_df.columns),
            )
            return {
                "error": f"Audience CSV missing entity_id column. Columns: {list(segment_df.columns)}",
                "generated": 0,
            }
        total_rows = len(segment_df)
        for _, row in segment_df.iterrows():
            pid = str(row.get(pid_col, ""))
            if not pid or pid == "nan":
                continue
            if leads_crud.get_lead_by_person_id(db, data_source_id, pid):
                continue
            rows_to_process.append((pid, row))
    else:
        total_rows = len(sample_rows)
        for entity in sample_rows:
            pid = str(entity.get("entity_id") or entity.get("id") or "")
            if not pid or pid == "nan":
                continue
            if leads_crud.get_lead_by_person_id(db, data_source_id, pid):
                continue
            rows_to_process.append((pid, {}))

    logger.info(
        "[/new_leads] STEP 5/7 dedup kept=%s skipped=%s total=%s",
        len(rows_to_process), total_rows - len(rows_to_process), total_rows,
    )

    if not rows_to_process:
        return {"message": f"No available leads for audience \"{target_persona_name}\".", "generated": 0}

    # ── STEP 6/7: Enrichment (batched) ────────────────────────────────────────
    all_pids = [pid for pid, _ in rows_to_process]
    profile_map: Dict[str, Any] = {}
    use_v2_enrich = not csv_key   # AI-ICP path already used v2 MCP calls

    batches = [all_pids[i:i + 1000] for i in range(0, len(all_pids), 1000)]
    logger.info(
        "[/new_leads] STEP 6/7 enrichment tool=%s batches=%s total_ids=%s",
        "entity_enrich" if use_v2_enrich else "get_person",
        len(batches), len(all_pids),
    )
    for idx, batch in enumerate(batches, start=1):
        try:
            if use_v2_enrich:
                res = entity_enrich(
                    entity_ids=batch,
                    entity_type=detected_entity_type,
                    domains=enrich_domains,
                )
                pid_key = "entity_id"
            else:
                res = call_mcp_tool("get_person", {"person_ids": batch, "domains": ENRICH_DOMAINS})
                pid_key = "person_id"

            if res and isinstance(res, dict) and res.get("profiles"):
                for p in res["profiles"]:
                    profile_map[str(p.get(pid_key))] = p
                logger.info(
                    "[/new_leads] STEP 6/7 batch %s/%s size=%s profiles=%s",
                    idx, len(batches), len(batch), len(res["profiles"]),
                )
                # DIAG (one-shot): dump first profile's domain-key shape so we
                # can see what External is actually returning for name/email/phone.
                if idx == 1 and res["profiles"]:
                    _diag_p = res["profiles"][0]
                    _diag_domains = _diag_p.get("domains", {}) if isinstance(_diag_p, dict) else {}
                    logger.info(
                        "[/new_leads] STEP 6/7 DIAG-SHAPE profile_keys=%s domain_keys=%s "
                        "name=%r names=%r email=%r emails=%r phone=%r phones=%r",
                        list(_diag_p.keys()) if isinstance(_diag_p, dict) else type(_diag_p).__name__,
                        list(_diag_domains.keys()) if isinstance(_diag_domains, dict) else type(_diag_domains).__name__,
                        (repr(_diag_domains.get("name"))[:200] if isinstance(_diag_domains, dict) else None),
                        (repr(_diag_domains.get("names"))[:200] if isinstance(_diag_domains, dict) else None),
                        (repr(_diag_domains.get("email"))[:200] if isinstance(_diag_domains, dict) else None),
                        (repr(_diag_domains.get("emails"))[:200] if isinstance(_diag_domains, dict) else None),
                        (repr(_diag_domains.get("phone"))[:200] if isinstance(_diag_domains, dict) else None),
                        (repr(_diag_domains.get("phones"))[:200] if isinstance(_diag_domains, dict) else None),
                    )

            else:
                logger.error(
                    "[/new_leads] STEP 6/7 batch %s/%s size=%s returned no profiles (keys=%s)",
                    idx, len(batches), len(batch),
                    list(res.keys()) if isinstance(res, dict) else type(res).__name__,
                )
        except Exception as enrich_err:
            logger.error(
                "[/new_leads] STEP 6/7 batch %s/%s failed: %s",
                idx, len(batches), enrich_err,
            )
    logger.info(
        "[/new_leads] STEP 6/7 enrichment done profiles=%s/%s",
        len(profile_map), len(all_pids),
    )

    # ── STEP 7/7: Build + score + insert ──────────────────────────────────────
    # Pass A: build lead_data dicts and compute per-lead match counts.
    built: List[tuple] = []   # (lead_data, match_count)
    # DIAG: count how often we end up with empty contact fields so we can
    # tell whether the issue is "enrichment returned nothing" vs
    # "enrichment returned a different shape than we read".
    _diag_empty_name = 0
    _diag_empty_email = 0
    _diag_empty_phone = 0
    _diag_first_empty_logged = False
    for pid, row in rows_to_process:

        raw_profile = profile_map.get(pid)

        if not raw_profile or "error" in raw_profile:
            if isinstance(row, pd.Series) or isinstance(row, dict):
                raw_data = sanitize_nan(row.to_dict() if hasattr(row, "to_dict") else dict(row))
            else:
                raw_data = {}
            person_data = raw_data
            if raw_data:
                person_data["enrichment_error"] = True
            phones_list = []
            emails_list = []
        else:
            person_data = sanitize_nan(raw_profile.get("domains", {}))
            phones_list = person_data.get("phones") or []
            emails_list = person_data.get("emails") or []

        # Name — prefer audience CSV name1, fall back to enrichment names domain
        raw_name = ""
        if isinstance(row, pd.Series) and "name1" in row.index:
            raw_name = row.get("name1", "")
        elif isinstance(row, dict):
            raw_name = row.get("name1", "")
        if raw_name and str(raw_name).strip() not in ("", "nan"):
            name_dict = {"full_name": str(raw_name).strip()}
        else:
            name_dict = clean_json(person_data.get("name", {}))

        names_list = person_data.get("names") or []
        first_name = names_list[0].get("first_name") if names_list and isinstance(names_list[0], dict) else None
        last_name = names_list[0].get("last_name") if names_list and isinstance(names_list[0], dict) else None
        if not first_name and not last_name:
            full = name_dict.get("full_name", "").strip()
            if full:
                parts = full.split(" ", 1)
                first_name = parts[0] or None
                last_name = parts[1] if len(parts) > 1 else None

        employment_data = clean_json(person_data.get("employment", {}))
        occ_cat = employment_data.get("occupation_detail")
        title = (
            (occ_cat.get("value") if isinstance(occ_cat, dict) else occ_cat)
            or employment_data.get("attribute_value")
            or None
        )

        # Contact extraction — v2 uses "email"/"phone", v1 uses "email_address"/"phone_number".
        def _email_at(i: int) -> Optional[str]:
            if i < len(emails_list) and isinstance(emails_list[i], dict):
                return emails_list[i].get("email") or emails_list[i].get("email_address")
            return None

        def _phone_at(i: int) -> Optional[str]:
            if i < len(phones_list) and isinstance(phones_list[i], dict):
                return phones_list[i].get("phone") or phones_list[i].get("phone_number")
            return None

        primary_email = _email_at(0)
        primary_phone = _phone_at(0)

        # DIAG: track and one-shot log when name/email/phone are all empty
        # so we can see what the enrichment payload actually contained.
        _name_empty = not first_name and not last_name
        _email_empty = not primary_email
        _phone_empty = not primary_phone
        if _name_empty:
            _diag_empty_name += 1
        if _email_empty:
            _diag_empty_email += 1
        if _phone_empty:
            _diag_empty_phone += 1
        # Relaxed gate: fire DIAG-EMPTY even when raw_profile is None — that case
        # is *the* failure mode we most want to debug ("no enrichment returned"),
        # and the previous gate hid it.
        if (
            not _diag_first_empty_logged
            and (_name_empty or _email_empty or _phone_empty)
        ):
            _diag_first_empty_logged = True
            try:
                _pd_keys = list(person_data.keys()) if isinstance(person_data, dict) else type(person_data).__name__
            except Exception:
                _pd_keys = "n/a"
            logger.info(
                "[/new_leads] STEP 7/7 DIAG-EMPTY pid=%s raw_profile=%s domain_keys=%s "
                "name_empty=%s email_empty=%s phone_empty=%s "
                "name_field=%r names_field=%r email_field=%r emails_field=%r "
                "phone_field=%r phones_field=%r",
                pid,
                ("present" if raw_profile else "MISSING"),
                _pd_keys,
                _name_empty, _email_empty, _phone_empty,
                (repr(person_data.get("name"))[:200] if isinstance(person_data, dict) else None),
                (repr(person_data.get("names"))[:200] if isinstance(person_data, dict) else None),
                (repr(person_data.get("email"))[:200] if isinstance(person_data, dict) else None),
                (repr(person_data.get("emails"))[:200] if isinstance(person_data, dict) else None),
                (repr(person_data.get("phone"))[:200] if isinstance(person_data, dict) else None),
                (repr(person_data.get("phones"))[:200] if isinstance(person_data, dict) else None),
            )


        # Score against the full enrichment profile — matches persona.key_traits[].value
        # substrings (see _count_persona_matches for rationale).
        match_count = _count_persona_matches(
            full_profile=person_data,
            persona=target_persona,
        )

        # ── STEP 7/7 BRANCH: build lead_data per entity_type ─────────────────
        if is_business:
            # Business path: External returns plural keys — names[], websites[], socials[]
            names_list_biz   = person_data.get("names") or []
            websites_list    = person_data.get("websites") or []
            socials_list     = person_data.get("socials") or []

            company_name = (
                names_list_biz[0].get("name")
                if names_list_biz and isinstance(names_list_biz[0], dict)
                else None
            )
            biz_website = (
                websites_list[0].get("url") or websites_list[0].get("website")
                if websites_list and isinstance(websites_list[0], dict)
                else None
            )
            # LinkedIn or first social handle
            biz_social = (
                socials_list[0] if socials_list and isinstance(socials_list[0], dict)
                else None
            )

            # Title for business = primary industry signal
            industry_blob = clean_json(person_data.get("industry", {}))
            biz_title = (
                industry_blob.get("industry")
                or industry_blob.get("sub_industry")
                or None
            ) if isinstance(industry_blob, dict) else None

            lead_data = {
                "person_id":    pid,
                "entity_type":  "business",
                "first_name":   None,
                "last_name":    None,
                "company_name": company_name,
                "website":      biz_website,
                "title":        biz_title,
                "category":     category,
                "persona":      target_persona_name,
                # Scores filled in Pass B
                "best_segment_score": None,
                "all_segment_scores": None,
                "email":  primary_email,
                "phone":  primary_phone,
                "email1": _email_at(0), "email2": _email_at(1), "email3": _email_at(2),
                "phone1": _phone_at(0), "phone2": _phone_at(1), "phone3": _phone_at(2),
                "lead_source":    LEAD_SOURCE_GENERATED,
                "data_source_id": data_source_id,
                "pipeline_run_id": pipeline_run_id,
                "created_at":     datetime.utcnow(),
                "full_profile":   person_data,
                "name":           {"full_name": company_name} if company_name else {},
                "address":        person_data.get("addresses") or person_data.get("address") or [],
                # Business JSONB blobs — person blobs stay NULL
                "about":     clean_json(person_data.get("about", {})),
                "appstore":  clean_json(person_data.get("appstore", {})),
                "digital":   clean_json(person_data.get("digital", {})),
                "funding":   clean_json(person_data.get("funding", {})),
                "hiring":    clean_json(person_data.get("hiring", {})),
                "industry":  industry_blob,
                "techstack": clean_json(person_data.get("techstack", {})),
                "social":    biz_social,
            }
        else:
            # Person path — existing logic unchanged
            domain_blobs = {
                "demographic": clean_json(person_data.get("demographic", {})),
                "financial":   clean_json(person_data.get("financial", {})),
                "household":   clean_json(person_data.get("household", {})),
                "interest":    clean_json(person_data.get("interest", {})),
                "lifestyle":   clean_json(person_data.get("lifestyle", {})),
                "political":   clean_json(person_data.get("political", {})),
                "purchase":    clean_json(person_data.get("purchase", {})),
                "content":     clean_json(person_data.get("content", {})),
                # intent / affinity often hold the cluster-named traits
                "intent":      clean_json(person_data.get("intent", {})),
                "affinity":    clean_json(person_data.get("affinity", {})),
            }

            lead_data = {
                "person_id":   pid,
                "entity_type": "person",
                "first_name":  first_name,
                "last_name":   last_name,
                "title":       title,
                "category":    category,
                "persona":     target_persona_name,
                # Scores filled in Pass B
                "best_segment_score": None,
                "all_segment_scores": None,
                "email":  primary_email,
                "phone":  primary_phone,
                "email1": _email_at(0), "email2": _email_at(1), "email3": _email_at(2),
                "phone1": _phone_at(0), "phone2": _phone_at(1), "phone3": _phone_at(2),
                "lead_source":    LEAD_SOURCE_GENERATED,
                "data_source_id": data_source_id,
                "pipeline_run_id": pipeline_run_id,
                "created_at":     datetime.utcnow(),
                "full_profile":   person_data,
                "name":           name_dict,
                "address":        person_data.get("addresses") or person_data.get("address") or [],
                "employment":     employment_data,
                **domain_blobs,
            }
        built.append((lead_data, match_count))

    # DIAG: summary of empty-field rates after building all rows. If these are
    # near 100% something is wrong with the enrichment shape (or domain list).
    if built:
        logger.info(
            "[/new_leads] STEP 7/7 DIAG-SUMMARY rows=%s empty_name=%s empty_email=%s empty_phone=%s",
            len(built), _diag_empty_name, _diag_empty_email, _diag_empty_phone,
        )

    # Pass B: normalize match counts → absolute scores and write back.
    # Score is relative to the persona's total key-trait count, NOT the batch min/max.
    # => 99.99 means "matches every key trait"; 85.01 means "matches none".
    total_traits = len(target_persona.get("key_traits") or [])

    counts = [c for _, c in built]
    scores = _assign_absolute_scores(counts, total_traits)
    if counts:
        logger.info(
            "[/new_leads] STEP 7/7 scoring: total_traits=%s matches min=%s max=%s avg=%.2f → scores min=%.2f max=%.2f",
            total_traits,
            min(counts), max(counts), sum(counts) / len(counts),
            min(scores), max(scores),
        )


    for (lead_data, _), score in zip(built, scores):
        lead_data["best_segment_score"] = score
        lead_data["all_segment_scores"] = {category: score}

    logger.info("[/new_leads] STEP 7/7 inserting rows=%s into leads", len(built))

    # Pass C: insert (single commit for the batch).
    saved_count = 0
    last_err = None
    for lead_data, _ in built:
        try:
            leads_crud.create_lead(db, lead_data)
            saved_count += 1
        except Exception as insert_err:
            last_err = insert_err
            logger.error(
                "[/new_leads] STEP 7/7 insert failed pid=%s err=%s",
                lead_data.get("person_id"), insert_err,
            )
    try:
        db.commit()
    except Exception as commit_err:
        db.rollback()
        logger.error("[/new_leads] STEP 7/7 commit failed: %s", commit_err)
        return {"error": f"DB commit error: {commit_err}", "generated": 0}

    logger.info(
        "[/new_leads] DONE saved=%s/%s category=%r persona=%r strategy=%s",
        saved_count, len(built), category, target_persona_name, strategy,
    )

    if saved_count == 0:
        msg = f"No available leads for audience \"{target_persona_name}\"."
        if last_err:
            msg += f" (last insert error: {last_err})"
        return {"message": msg, "generated": 0}

    return {
        "message": f"Successfully generated {saved_count} leads for \"{category}\" / \"{target_persona_name}\".",
        "generated": saved_count,
        "persona": target_persona_name,
        "category": category,
        "strategy": strategy,
    }



def discover_leads_from_query(
    db: Session,
    query: str,
    category: str,
    data_source: str,
    limit: int = 100,
    top_n_traits: int = 10,
    domains: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    Discover new leads using natural language → trait_search → entity_find → entity_enrich.

    Pipeline:
        1. trait_search(query) → top N traits with trait_hashes
        2. Build OR expression from trait hashes
        3. entity_find_by_expression(expression, geo, csv) → audience CSV
        4. Download CSV, dedup against existing leads
        5. Batch entity_enrich → enrichment profiles
        6. Save leads to DB

    Args:
        db: Database session
        query: Natural language description (e.g. "people interested in soccer")
        category: Category label for saved leads
        data_source: Data source name (from header)
        limit: Max leads to generate
        top_n_traits: How many traits to use from trait_search
        domains: Optional domain filter for trait_search

    Returns:
        Dict with generation results, trait info, and counts
    """
    # ── Resolve data source ──────────────────────────────────────────────────
    ds = get_data_source_by_name(db, data_source)
    if not ds:
        return {"error": f"Data source '{data_source}' not found", "generated": 0}
    data_source_id = ds.id

    # ── STEP 1: trait_search — natural language → matching traits ─────────
    logger.info(f"trait_search: query=\"{query}\", top_n={top_n_traits}, domains={domains}")
    search_result = trait_search(
        query=query,
        entity_type="person",
        limit=top_n_traits,
        domains=domains,
    )

    if not search_result or not isinstance(search_result, dict) or "results" not in search_result:
        err_msg = search_result if isinstance(search_result, str) else "No results returned"
        return {
            "error": f"trait_search failed for query \"{query}\": {err_msg}",
            "generated": 0,
        }

    traits = search_result["results"]
    if not traits:
        return {
            "error": f"No matching traits found for query: \"{query}\"",
            "generated": 0,
        }

    trait_hashes = [t["trait_hash"] for t in traits if t.get("trait_hash")]
    if not trait_hashes:
        return {
            "error": "trait_search returned traits but none had trait_hash",
            "generated": 0,
        }

    # Summarise traits for the response
    traits_summary = [
        {
            "domain": t.get("domain"),
            "name": t.get("name"),
            "value": t.get("value"),
            "similarity_score": t.get("similarity_score"),
            "size": t.get("size"),
        }
        for t in traits
    ]

    logger.info(f"trait_search returned {len(traits)} traits, {len(trait_hashes)} hashes")

    # ── STEP 2: Build OR expression from trait hashes ────────────────────
    or_expression = " OR ".join(trait_hashes)
    logger.info(f"Built OR expression from {len(trait_hashes)} hashes ({len(or_expression)} chars)")

    # ── STEP 3: entity_find_by_expression — audience discovery ───────────
    # Build optional geo filter from data source config
    location_filter = None
    if ds.geo_latitude and ds.geo_longitude and ds.geo_radius_miles:
        location_filter = {
            "latitude": ds.geo_latitude,
            "longitude": ds.geo_longitude,
            "radius": ds.geo_radius_miles,
            "unit": "miles",
        }
        logger.info(
            f"Geo filter: ({ds.geo_latitude}, {ds.geo_longitude}) "
            f"radius {ds.geo_radius_miles}mi"
        )

    find_result = entity_find_by_expression(
        expression=or_expression,
        entity_type="person",
        location=location_filter,
        identifier_types=["email", "phone", "name"],
        audience_limit=limit,
        export_format="csv",
        workflow_id=ds.workflow_id if hasattr(ds, "workflow_id") else None,
    )

    if not find_result or not isinstance(find_result, dict):
        err_msg = find_result if isinstance(find_result, str) else "No response returned"
        return {"error": f"entity_find failed: {err_msg}", "generated": 0}

    total_matched = find_result.get("total", 0)

    # Get CSV export URL
    export_info = find_result.get("export") or {}
    if not isinstance(export_info, dict):
        export_info = {}
    download_url = export_info.get("url")

    if not download_url:
        if total_matched == 0:
            return {
                "message": f"No matching audience found for query \"{query}\".",
                "generated": 0,
                "traits_used": len(trait_hashes),
                "traits": traits_summary,
                "total_audience_matched": 0,
            }
        return {
            "error": f"entity_find matched {total_matched} but no CSV export URL returned.",
            "generated": 0,
        }

    # ── STEP 4: Download audience CSV and dedup ──────────────────────────
    try:
        r = requests.get(download_url, timeout=120)
        if r.status_code != 200:
            return {"error": f"Audience CSV download failed: HTTP {r.status_code}", "generated": 0}
        segment_df = pd.read_csv(StringIO(r.text))
    except Exception as e:
        return {"error": f"Audience CSV parse error: {str(e)}", "generated": 0}

    # Find entity_id / person_id column
    pid_col = None
    for col_name in ["entity_id", "person_id", "ENTITY_ID", "PERSON_ID"]:
        if col_name in segment_df.columns:
            pid_col = col_name
            break

    if not pid_col:
        return {
            "error": f"Audience CSV missing entity_id column. Columns: {list(segment_df.columns)}",
            "generated": 0,
        }

    # Dedup against existing leads
    rows_to_process = []
    for _, row in segment_df.iterrows():
        pid = str(row.get(pid_col, ""))
        if not pid or pid == "nan":
            continue
        existing = leads_crud.get_lead_by_person_id(db, data_source_id, pid)
        if existing:
            continue
        rows_to_process.append((pid, row))

    if not rows_to_process:
        return {
            "message": f"All {len(segment_df)} audience members already exist as leads.",
            "generated": 0,
            "traits_used": len(trait_hashes),
            "traits": traits_summary,
            "total_audience_matched": total_matched,
        }

    # ── STEP 5: Batch entity_enrich ──────────────────────────────────────
    all_pids = [pid for pid, _ in rows_to_process]
    profile_map = {}
    for batch_start in range(0, len(all_pids), 1000):
        batch = all_pids[batch_start:batch_start + 1000]
        try:
            res = entity_enrich(entity_ids=batch, domains=ENRICH_DOMAINS)
            if res and isinstance(res, dict) and res.get("profiles"):
                for p in res["profiles"]:
                    profile_map[str(p.get("entity_id"))] = p
        except Exception as enrich_err:
            logger.warning(f"entity_enrich batch failed: {enrich_err}")

    # ── STEP 6: Build and save each lead ─────────────────────────────────
    processed_count = 0
    for pid, row in rows_to_process:
        raw_profile = profile_map.get(pid)

        if not raw_profile or "error" in raw_profile:
            raw_data = sanitize_nan(row.to_dict())
            person_data = raw_data
            name_dict = {"full_name": raw_data.get("name1", "")} if raw_data.get("name1") else {}
            phones_list = []
            emails_list = []
        else:
            person_data = sanitize_nan(raw_profile.get("domains", {}))
            phones_list = person_data.get("phones") or []
            emails_list = person_data.get("emails") or []

        # Name extraction
        raw_name = row.get("name1", "") if "name1" in row.index else ""
        if raw_name and str(raw_name).strip() not in ("", "nan"):
            name_dict = {"full_name": str(raw_name).strip()}
        else:
            name_dict = clean_json(person_data.get("name", {}))

        names_list = person_data.get("names") or []
        first_name = None
        last_name = None
        if names_list and isinstance(names_list[0], dict):
            first_name = names_list[0].get("first_name") or None
            last_name = names_list[0].get("last_name") or None
        if not first_name and not last_name:
            full = name_dict.get("full_name", "").strip()
            if full:
                parts = full.split(" ", 1)
                first_name = parts[0] or None
                last_name = parts[1] if len(parts) > 1 else None

        # Contact extraction — External v2 returns "email"/"phone"; v1 returned
        # "email_address"/"phone_number". Try both so we work against either
        # backend version.
        def _email_at(i: int) -> Optional[str]:
            if i < len(emails_list) and isinstance(emails_list[i], dict):
                return emails_list[i].get("email") or emails_list[i].get("email_address")
            return None

        def _phone_at(i: int) -> Optional[str]:
            if i < len(phones_list) and isinstance(phones_list[i], dict):
                return phones_list[i].get("phone") or phones_list[i].get("phone_number")
            return None

        primary_email = _email_at(0)
        primary_phone = _phone_at(0)

        # Employment / title
        employment_data = clean_json(person_data.get("employment", {}))
        occ_cat = employment_data.get("occupation_detail")
        title = (
            (occ_cat.get("value") if isinstance(occ_cat, dict) else occ_cat)
            or employment_data.get("attribute_value")
            or None
        )

        # Discover leads are not persona-scored — assign a randomized score
        # in the _DISCOVER_SCORE_MIN..MAX band (per lead) so the UI has
        # something to sort by instead of every lead tying at 100.0.
        # Roll once per lead so best_segment_score and all_segment_scores
        # stay consistent for the same row.
        discover_score = round(
            random.uniform(_DISCOVER_SCORE_MIN, _DISCOVER_SCORE_MAX), 2
        )

        lead_data = {
            "person_id": pid,
            "first_name": first_name,
            "last_name": last_name,
            "title": title,
            "category": category,
            "persona": None,
            "best_segment_score": discover_score,
            "all_segment_scores": {category: discover_score},
            "email": primary_email,
            "phone": primary_phone,
            "email1": _email_at(0),
            "email2": _email_at(1),
            "email3": _email_at(2),
            "phone1": _phone_at(0),
            "phone2": _phone_at(1),
            "phone3": _phone_at(2),
            "lead_source": LEAD_SOURCE_GENERATED,
            "data_source_id": data_source_id,
            "pipeline_run_id": None,
            "description": f"Discovered via: \"{query}\"",
            "created_at": datetime.utcnow(),
            "full_profile": person_data,
            "name": name_dict,
            # Fix: MCP returns "addresses" (plural, array) not "address" (singular, dict)
            "address": person_data.get("addresses") or person_data.get("address") or [],
            "employment": employment_data,
            "demographic": clean_json(person_data.get("demographic", {})),
            "financial": clean_json(person_data.get("financial", {})),
            "household": clean_json(person_data.get("household", {})),
            "interest": clean_json(person_data.get("interest", {})),
            "lifestyle": clean_json(person_data.get("lifestyle", {})),
            "political": clean_json(person_data.get("political", {})),
            "purchase": clean_json(person_data.get("purchase", {})),
            "content": clean_json(person_data.get("content", {})),
        }

        try:
            leads_crud.create_lead(db, lead_data)
            db.commit()
            processed_count += 1
        except Exception as insert_err:
            db.rollback()
            logger.error(f"Lead insert error for person_id={pid}: {insert_err}")
            continue

    return {
        "message": f"Successfully discovered {processed_count} leads for \"{query}\".",
        "generated": processed_count,
        "query": query,
        "category": category,
        "traits_used": len(trait_hashes),
        "traits": traits_summary,
        "total_audience_matched": total_matched,
    }


def generate_leads_from_expression(
    db: Session,
    expression: str,
    category: str,
    data_source: str,
    count: int = 50,
    audience_label: Optional[str] = None,
    persona_label: Optional[str] = None,
    pipeline_run_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Generate leads from a pre-built boolean expression of trait_hashes.

    Mirrors the audience pipeline used by ``discover_leads_from_query`` but
    skips the ``trait_search`` step — the LLM passes its own boolean
    expression (``hash1 OR hash2 AND hash3`` etc.) and we go straight to
    ``entity_find_by_expression`` → CSV → dedup → enrich → save.

    Logs each step under the ``[generate_leads_from_expression]`` prefix so
    failures can be traced.

    Args:
        db: SQLAlchemy session
        expression: Boolean expression of trait_hash tokens
        category: Category label to tag the leads with (becomes Lead.category)
        data_source: Data source name (e.g. "zoom-info") — must already exist
        count: Maximum leads to return from the expression match (audience_limit)
        audience_label: Optional human-readable label for description field
        pipeline_run_id: Optional pipeline_run_id to associate with leads

    Returns:
        Dict with keys: generated, message, query/expression, category,
        total_audience_matched, error (on failure).
    """
    log_prefix = "[generate_leads_from_expression]"

    expr = (expression or "").strip()
    if not expr:
        logger.error("%s STEP 1 ✗ empty expression", log_prefix)
        return {"error": "Empty expression provided.", "generated": 0}

    cat = (category or "").strip()
    if not cat:
        logger.error("%s STEP 1 ✗ no category provided", log_prefix)
        return {"error": "Category is required for expression-based generation.", "generated": 0}

    # ── STEP 1: Resolve data_source_id and DataSource row ─────────────────
    data_source_id = get_data_source_id_by_name(db, data_source)
    if not data_source_id:
        logger.error("%s STEP 1 ✗ data_source=%r not found", log_prefix, data_source)
        return {"error": f"Data source '{data_source}' not found.", "generated": 0}

    ds = db.query(DataSource).filter(DataSource.id == data_source_id).first()
    if not ds:
        logger.error("%s STEP 1 ✗ DataSource id=%s missing", log_prefix, data_source_id)
        return {"error": "Data source row missing.", "generated": 0}

    logger.info(
        "%s STEP 1 ✓ data_source_id=%s expression_len=%s category=%r count=%s",
        log_prefix, data_source_id, len(expr), cat, count,
    )
    logger.info(
        "%s STEP 1 ✓ FULL expression: %s",
        log_prefix, expr,
    )

    # ── STEP 2: entity_find_by_expression ─────────────────────────────────
    location_filter = None
    if ds.geo_latitude and ds.geo_longitude and ds.geo_radius_miles:
        location_filter = {
            "latitude": ds.geo_latitude,
            "longitude": ds.geo_longitude,
            "radius": ds.geo_radius_miles,
            "unit": "miles",
        }

    try:
        find_result = entity_find_by_expression(
            expression=expr,
            entity_type="person",
            location=location_filter,
            identifier_types=["email", "phone", "name"],
            audience_limit=count,
            export_format="csv",
            workflow_id=ds.workflow_id if hasattr(ds, "workflow_id") else None,
        )
    except Exception as find_err:
        logger.exception("%s STEP 2 ✗ entity_find_by_expression raised", log_prefix)
        return {"error": f"entity_find raised: {find_err}", "generated": 0}

    if not find_result or not isinstance(find_result, dict):
        err_msg = find_result if isinstance(find_result, str) else "No response returned"
        logger.error("%s STEP 2 ✗ bad result=%r", log_prefix, err_msg)
        return {"error": f"entity_find failed: {err_msg}", "generated": 0}

    total_matched = find_result.get("total", 0)
    export_info = find_result.get("export") or {}
    if not isinstance(export_info, dict):
        export_info = {}
    download_url = export_info.get("url")

    logger.info(
        "%s STEP 2 ✓ total_matched=%s download_url_present=%s",
        log_prefix, total_matched, bool(download_url),
    )

    if not download_url:
        if total_matched == 0:
            return {
                "message": "No matching audience found for the given expression.",
                "generated": 0,
                "expression": expr,
                "category": cat,
                "total_audience_matched": 0,
            }
        return {
            "error": f"entity_find matched {total_matched} but no CSV export URL returned.",
            "generated": 0,
        }

    # ── STEP 3: Download CSV and dedup ────────────────────────────────────
    try:
        r = requests.get(download_url, timeout=120)
        if r.status_code != 200:
            logger.error("%s STEP 3 ✗ CSV download status=%s", log_prefix, r.status_code)
            return {"error": f"Audience CSV download failed: HTTP {r.status_code}", "generated": 0}
        segment_df = pd.read_csv(StringIO(r.text))
    except Exception as e:
        logger.exception("%s STEP 3 ✗ CSV parse error", log_prefix)
        return {"error": f"Audience CSV parse error: {str(e)}", "generated": 0}

    pid_col = None
    for col_name in ["entity_id", "person_id", "ENTITY_ID", "PERSON_ID"]:
        if col_name in segment_df.columns:
            pid_col = col_name
            break
    if not pid_col:
        logger.error("%s STEP 3 ✗ entity_id column missing in CSV", log_prefix)
        return {
            "error": f"Audience CSV missing entity_id column. Columns: {list(segment_df.columns)}",
            "generated": 0,
        }

    rows_to_process = []
    for _, row in segment_df.iterrows():
        pid = str(row.get(pid_col, ""))
        if not pid or pid == "nan":
            continue
        existing = leads_crud.get_lead_by_person_id(db, data_source_id, pid)
        if existing:
            continue
        rows_to_process.append((pid, row))

    logger.info(
        "%s STEP 3 ✓ csv_rows=%s new_after_dedup=%s",
        log_prefix, len(segment_df), len(rows_to_process),
    )

    if not rows_to_process:
        return {
            "message": f"All {len(segment_df)} audience members already exist as leads.",
            "generated": 0,
            "expression": expr,
            "category": cat,
            "total_audience_matched": total_matched,
        }

    # ── STEP 4: Batch entity_enrich ───────────────────────────────────────
    all_pids = [pid for pid, _ in rows_to_process]
    profile_map = {}
    for batch_start in range(0, len(all_pids), 1000):
        batch = all_pids[batch_start:batch_start + 1000]
        batch_idx = (batch_start // 1000) + 1
        try:
            res = entity_enrich(entity_ids=batch, domains=ENRICH_DOMAINS)
            # DIAG: tell us *exactly* what entity_enrich returned for this batch
            # (the existing if/else swallowed empty/None/error responses silently).
            if res is None:
                logger.error(
                    "%s STEP 4 batch %s: entity_enrich returned None (batch_size=%s, sample_pids=%s)",
                    log_prefix, batch_idx, len(batch), batch[:3],
                )
            elif not isinstance(res, dict):
                logger.error(
                    "%s STEP 4 batch %s: entity_enrich returned non-dict type=%s repr=%r",
                    log_prefix, batch_idx, type(res).__name__, repr(res)[:300],
                )
            elif not res.get("profiles"):
                logger.error(
                    "%s STEP 4 batch %s: entity_enrich returned no profiles. keys=%s error=%r trace=%r batch_size=%s sample_pids=%s",
                    log_prefix, batch_idx, list(res.keys()),
                    res.get("error"), res.get("tool_trace_id"),
                    len(batch), batch[:3],
                )
            else:
                for p in res["profiles"]:
                    profile_map[str(p.get("entity_id"))] = p
                logger.info(
                    "%s STEP 4 batch %s: entity_enrich profiles=%s/%s first_keys=%s first_eid=%r",
                    log_prefix, batch_idx, len(res["profiles"]), len(batch),
                    (list(res["profiles"][0].keys()) if isinstance(res["profiles"][0], dict) else None),
                    (res["profiles"][0].get("entity_id") if isinstance(res["profiles"][0], dict) else None),
                )
        except Exception as enrich_err:
            logger.exception(
                "%s STEP 4 batch %s entity_enrich raised: %s",
                log_prefix, batch_idx, enrich_err,
            )

    logger.info("%s STEP 4 ✓ enriched=%s/%s", log_prefix, len(profile_map), len(all_pids))


    # ── STEP 5: Build and save each lead ──────────────────────────────────
    description = f"Generated via expression: \"{audience_label or cat}\""
    processed_count = 0

    for pid, row in rows_to_process:
        raw_profile = profile_map.get(pid)

        if not raw_profile or "error" in raw_profile:
            raw_data = sanitize_nan(row.to_dict())
            person_data = raw_data
            name_dict = {"full_name": raw_data.get("name1", "")} if raw_data.get("name1") else {}
            phones_list = []
            emails_list = []
        else:
            person_data = sanitize_nan(raw_profile.get("domains", {}))
            phones_list = person_data.get("phones") or []
            emails_list = person_data.get("emails") or []

        raw_name = row.get("name1", "") if "name1" in row.index else ""
        if raw_name and str(raw_name).strip() not in ("", "nan"):
            name_dict = {"full_name": str(raw_name).strip()}
        else:
            name_dict = clean_json(person_data.get("name", {}))

        names_list = person_data.get("names") or []
        first_name = None
        last_name = None
        if names_list and isinstance(names_list[0], dict):
            first_name = names_list[0].get("first_name") or None
            last_name = names_list[0].get("last_name") or None
        if not first_name and not last_name:
            full = name_dict.get("full_name", "").strip()
            if full:
                parts = full.split(" ", 1)
                first_name = parts[0] or None
                last_name = parts[1] if len(parts) > 1 else None

        # Contact extraction — External v2 returns "email"/"phone"; v1 returned
        # "email_address"/"phone_number". Try both so we work against either
        # backend version.
        def _email_at(i: int) -> Optional[str]:
            if i < len(emails_list) and isinstance(emails_list[i], dict):
                return emails_list[i].get("email") or emails_list[i].get("email_address")
            return None

        def _phone_at(i: int) -> Optional[str]:
            if i < len(phones_list) and isinstance(phones_list[i], dict):
                return phones_list[i].get("phone") or phones_list[i].get("phone_number")
            return None

        primary_email = _email_at(0)
        primary_phone = _phone_at(0)

        employment_data = clean_json(person_data.get("employment", {}))
        occ_cat = employment_data.get("occupation_detail")
        title = (
            (occ_cat.get("value") if isinstance(occ_cat, dict) else occ_cat)
            or employment_data.get("attribute_value")
            or None
        )

        # Same scoring band as discover_leads_from_query — these are not
        # persona-scored, but a small randomized band lets the UI sort
        # something useful.
        discover_score = round(
            random.uniform(_DISCOVER_SCORE_MIN, _DISCOVER_SCORE_MAX), 2
        )

        lead_data = {
            "person_id": pid,
            "first_name": first_name,
            "last_name": last_name,
            "title": title,
            "category": cat,
            "persona": persona_label or audience_label or None,
            "best_segment_score": discover_score,
            "all_segment_scores": {cat: discover_score},
            "email": primary_email,
            "phone": primary_phone,
            "email1": _email_at(0),
            "email2": _email_at(1),
            "email3": _email_at(2),
            "phone1": _phone_at(0),
            "phone2": _phone_at(1),
            "phone3": _phone_at(2),
            "lead_source": LEAD_SOURCE_GENERATED,
            "data_source_id": data_source_id,
            "pipeline_run_id": pipeline_run_id,
            "description": description,
            "created_at": datetime.utcnow(),
            "full_profile": person_data,
            "name": name_dict,
            "address": person_data.get("addresses") or person_data.get("address") or [],
            "employment": employment_data,
            "demographic": clean_json(person_data.get("demographic", {})),
            "financial": clean_json(person_data.get("financial", {})),
            "household": clean_json(person_data.get("household", {})),
            "interest": clean_json(person_data.get("interest", {})),
            "lifestyle": clean_json(person_data.get("lifestyle", {})),
            "political": clean_json(person_data.get("political", {})),
            "purchase": clean_json(person_data.get("purchase", {})),
            "content": clean_json(person_data.get("content", {})),
        }

        try:
            leads_crud.create_lead(db, lead_data)
            db.commit()
            processed_count += 1
        except Exception as insert_err:
            db.rollback()
            logger.error("%s STEP 5 lead insert error pid=%s: %s", log_prefix, pid, insert_err)
            continue

    logger.info(
        "%s STEP 5 ✓ DONE generated=%s category=%r",
        log_prefix, processed_count, cat,
    )

    return {
        "message": f"Successfully generated {processed_count} leads from the expression.",
        "generated": processed_count,
        "expression": expr,
        "category": cat,
        "persona": persona_label or audience_label,
        "total_audience_matched": total_matched,
    }


def calculate_lead_scores(
    lead_profile: Dict[str, Any],
    icp_list: list,
    person_id: str = ""
) -> Dict[str, Any]:
    """
    Calculate lead scores against all ICP templates using multi-tier matching.

    Scoring Strategy:
    - Tier 1: Exact match (domain + attribute + value), only lift > 1.0
    - Tier 2: Value-agnostic match (domain + attribute), if Tier 1 all zeros
    - Tier 3: Audience prevalence fallback, if Tier 1 and 2 all zeros
    - Logistic curve: maps raw score → 0-100 display score

    Args:
        lead_profile: Lead's enriched profile data
        icp_list: List of ICPTemplate objects to score against
        person_id: Person ID for deterministic tie-breaking

    Returns:
        Dict with best_category, best_score, all_scores, match_count
    """
    # Build the lead's trait fingerprint
    lead_attrs: set = set()
    score_domains = [
        'demographic', 'interest', 'financial', 'purchase', 'lifestyle',
        'household', 'political', 'affinity', 'intent'
    ]

    for domain in score_domains:
        domain_data = lead_profile.get(domain, {})
        if isinstance(domain_data, dict):
            for attr, details in domain_data.items():
                if isinstance(details, dict):
                    val = details.get('value')
                    if val is not None:
                        lead_attrs.add((domain, attr, str(val).lower()))

    lead_domain_attrs = {(d, a) for d, a, _ in lead_attrs}

    def trait_key(t):
        return (t.get('domain'), t.get('name'), str(t.get('value', '')).lower())

    def trait_da(t):
        return (t.get('domain'), t.get('name'))

    # Pre-collect deduped traits per ICP (clusters + top_distinctive_traits)
    def get_traits(icp):
        seen, traits = set(), []
        for c in (icp.clusters or []):
            k = trait_key(c)
            if all(k) and k not in seen:
                seen.add(k)
                traits.append(c)
        for t in (icp.icp_analysis or {}).get('top_distinctive_traits', []):
            k = trait_key(t)
            if all(k) and k not in seen:
                seen.add(k)
                traits.append(t)
        return traits

    icp_traits = {icp.category: get_traits(icp) for icp in icp_list}

    # Tier 1: Exact match (domain + attr + value), only lift > 1.0
    raw_scores: Dict[str, float] = {}
    for icp in icp_list:
        raw_scores[icp.category] = sum(
            t.get('lift', 1.0)
            for t in icp_traits[icp.category]
            if t.get('lift', 0) > 1.0 and trait_key(t) in lead_attrs
        )

    # Tier 2: Value-agnostic match (domain + attr only, half weight)
    partial_scores: Dict[str, float] = {}
    if all(s == 0.0 for s in raw_scores.values()):
        for icp in icp_list:
            seen_da: set = set()
            score = 0.0
            for t in icp_traits[icp.category]:
                if t.get('lift', 0) > 1.0:
                    da = trait_da(t)
                    if all(da) and da not in seen_da:
                        seen_da.add(da)
                        if da in lead_domain_attrs:
                            score += t.get('lift', 1.0) * 0.5
            partial_scores[icp.category] = score

    # Tier 3: Audience-prevalence fallback (exact match, any lift)
    fallback_scores: Dict[str, float] = {}
    if all(s == 0.0 for s in raw_scores.values()) and all(s == 0.0 for s in partial_scores.values()):
        for icp in icp_list:
            fallback_scores[icp.category] = sum(
                c.get('audience_prevalence', 0.0)
                for c in (icp.clusters or [])
                if all(trait_key(c)) and trait_key(c) in lead_attrs
            )

    # Select highest-priority tier
    if any(s > 0 for s in raw_scores.values()):
        score_pool = raw_scores
        display_base = raw_scores
    elif any(s > 0 for s in partial_scores.values()):
        score_pool = partial_scores
        display_base = partial_scores
    elif any(s > 0 for s in fallback_scores.values()):
        score_pool = fallback_scores
        display_base = fallback_scores
    else:
        score_pool = raw_scores
        display_base = raw_scores

    # Pick winner — deterministic hash tie-break
    best_cat = "Unclassified"
    best_score = 0.0
    tied: list = []
    for icp in icp_list:
        s = score_pool.get(icp.category, 0.0)
        if s > best_score:
            best_score = s
            best_cat = icp.category
            tied = [icp.category]
        elif s == best_score and s > 0:
            tied.append(icp.category)

    if len(tied) > 1:
        best_cat = tied[abs(hash(person_id or "x")) % len(tied)]

    # Logistic curve: raw → 0-100 display score
    def logistic(raw):
        return round((1 - 1 / (1 + raw)) * 100, 1) if raw > 0 else 0.0

    display_scores = {
        icp.category: logistic(display_base.get(icp.category, 0.0))
        for icp in icp_list
    }

    # Best-match segment always shows as 100 — makes the winning segment clear
    # and prevents logistic saturation from capping high-confidence leads below 100.
    if best_cat != "Unclassified" and display_scores.get(best_cat, 0.0) > 0:
        display_scores[best_cat] = 97.00

    return {
        "best_category": best_cat,
        "best_score": display_scores.get(best_cat, 0.0),
        "all_scores": display_scores,
        "match_count": len([s for s in raw_scores.values() if s > 0])
    }


def upsert_prospect(
    db: Session,
    prospect_data: dict,
    data_source_name: str
) -> None:
    """
    Safe upsert for Lead (uploaded prospects) with intelligent deduplication.

    Deduplication strategy:
    - With pipeline_run_id: Dedup by email + data_source_id + pipeline_run_id
    - Without pipeline_run_id: Dedup by email + data_source_id (lead scoring re-upload)

    Args:
        db: Database session
        prospect_data: Prospect data dictionary
        data_source_name: Data source name (e.g., "zoom-info", "indy-11")
    """
    from sqlalchemy import update as sa_update

    # Resolve data source name → FK id
    data_source_id = get_data_source_id_by_name(db, data_source_name)
    if not data_source_id:
        raise ValueError(f"Data source '{data_source_name}' not found")

    prospect_data['data_source_id'] = data_source_id
    prospect_data['lead_source'] = 'uploaded'

    email = prospect_data.get('email', '').strip()
    run_id = prospect_data.get('pipeline_run_id')

    if email:
        if run_id:
            filters = [
                Lead.email == email,
                Lead.data_source_id == data_source_id,
                Lead.pipeline_run_id == run_id,
                Lead.lead_source == 'uploaded',
            ]
        else:
            filters = [
                Lead.email == email,
                Lead.data_source_id == data_source_id,
                Lead.lead_source == 'uploaded',
            ]

        result = db.execute(
            sa_update(Lead)
            .where(*filters)
            .values(**prospect_data)
            .execution_options(synchronize_session="fetch")
        )
        if result.rowcount > 0:
            return  # Updated existing row — done

    # No email or no existing row found — insert new
    db.add(Lead(**prospect_data))
