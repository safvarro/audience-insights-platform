"""
ICP Service
Business logic for ICP (Ideal Customer Profile) operations
"""
import logging
import re
from datetime import datetime
from typing import Dict, List, Optional, Any

from sqlalchemy.orm import Session

from crud import icps, buyers as buyers_crud
from crud.data_sources import get_data_source_id_by_name
from core.config import SPORTS_KEYWORDS

logger = logging.getLogger(__name__)


def get_personas_with_metrics(
    db: Session,
    category: str,
    data_source: str,
    pipeline_run_id: Optional[str] = None
) -> Dict[str, Any]:
    """
    Get personas for a category with calculated metrics
    
    Args:
        db: Database session
        category: Category name
        data_source: Data source name (e.g., "zoom-info")
        pipeline_run_id: Optional pipeline run ID
    
    Returns:
        Dict with personas and metrics
    """
    # Convert data source name to ID
    data_source_id = get_data_source_id_by_name(db, data_source)
    if not data_source_id:
        return {"personas": [], "metrics": {}, "error": f"Data source '{data_source}' not found"}
    
    # Get ICP template
    icp = icps.get_icp_by_category(db, data_source_id, category, pipeline_run_id)
    if not icp:
        return {"personas": [], "metrics": {}}
    
    personas_list = icp.personas or []

    # Always compute live persona metrics from buyers.persona_list.
    # Priority:
    #   1. get_persona_metrics_live() — real persona_list assignments from DB
    #   2. calculate_persona_metrics() — weighted distribution fallback
    #      (used when persona mapping hasn't run yet / persona_list is all NULL)
    persona_metrics = buyers_crud.get_persona_metrics_live(
        db, category, data_source_id
    )

    # If live metrics returned no named personas (only Unknown or empty),
    # persona_list hasn't been populated yet — fall back to weighted distribution
    named_personas = {k: v for k, v in persona_metrics.items() if k != "Unknown"}
    if not named_personas:
        persona_metrics = buyers_crud.calculate_persona_metrics(
            db, category, personas_list, data_source_id
        )

    # Cache the live result back to the ICP table for other consumers
    try:
        icp.persona_metrics = persona_metrics
        icp.updated_at = datetime.utcnow()
        db.commit()
    except Exception:
        db.rollback()

    # Enrich personas with metrics
    enriched_personas = []
    for persona in personas_list:
        persona_name = persona.get("name", "Unknown")
        metrics = persona_metrics.get(persona_name, {
            "purchases": 0,
            "revenue": 0,
            "buyers": 0,
            "avg_purchases_per_buyer": 0
        })
        
        enriched_personas.append({
            **persona,
            "metrics": metrics
        })
    
    return {
        "personas": enriched_personas,
        "total_personas": len(enriched_personas),
        "category": category,
        "data_source": data_source
    }


def get_icp_details(
    db: Session,
    category: str,
    data_source: str,
    pipeline_run_id: Optional[str] = None
) -> Optional[Dict[str, Any]]:
    """
    Get complete ICP details including enriched insights
    
    Args:
        db: Database session
        category: Category name
        data_source: Data source name
        pipeline_run_id: Optional pipeline run ID
    
    Returns:
        Complete ICP data or None
    """
    # Convert data source name to ID
    data_source_id = get_data_source_id_by_name(db, data_source)
    if not data_source_id:
        return None
    
    icp = icps.get_icp_by_category(db, data_source_id, category, pipeline_run_id)
    if not icp:
        return None
    
    return {
        "id": icp.id,
        "category": icp.category,
        "workflow_id": getattr(icp, 'workflow_id', '') or '',
        "csv_key": getattr(icp, 'csv_key', '') or '',
        "personas": icp.personas,
        "clusters": icp.clusters,
        "icp_analysis": icp.icp_analysis,
        "enriched_insights": icp.enriched_insights,
        "persona_enriched_insights": icp.persona_enriched_insights,  # per-persona breakdown
        "market_context": icp.market_context,
        "persona_metrics": icp.persona_metrics,
        "merchandise_affinity_data": icp.merchandise_affinity_data,
        "food_beverage_affinity_data": icp.food_beverage_affinity_data,
        "messaging_recommendations_data": icp.messaging_recommendations_data,
        "stadium_distance_data": icp.stadium_distance_data,
        # V2 pipeline analytics columns
        "cross_sell_likelihood": icp.cross_sell_likelihood,  # {"Season Ticket": "12.5%"}
        "persona_overlap": icp.persona_overlap,              # {"Persona A": {"Persona B": 0.45}}
        "detected_schema": getattr(icp, 'detected_schema', None),
        "resolution_metrics": getattr(icp, 'resolution_metrics', None),
        "data_source_id": icp.data_source_id,
        "pipeline_run_id": icp.pipeline_run_id,
        "persona_generation_source": getattr(icp, 'persona_generation_source', None),
        "created_at": icp.created_at.isoformat() if icp.created_at else None,
        "updated_at": icp.updated_at.isoformat() if icp.updated_at else None
    }


def get_icp_orm(
    db: Session,
    category: str,
    data_source: str,
    pipeline_run_id: Optional[str] = None
):
    """
    Return the raw SQLAlchemy ORM object for an ICP so callers can mutate
    JSON columns (clusters, icp_analysis) and commit the changes to the DB.

    Used by routes/icp.py for on-the-fly cluster insight generation + caching.

    Args:
        db: Database session
        category: Category name
        data_source: Data source name
        pipeline_run_id: Optional pipeline run ID

    Returns:
        ICPTemplate ORM instance or None
    """
    data_source_id = get_data_source_id_by_name(db, data_source)
    if not data_source_id:
        return None
    return icps.get_icp_by_category(db, data_source_id, category, pipeline_run_id)


def get_all_icps_for_datasource(
    db: Session,
    data_source: str,
    pipeline_run_id: Optional[str] = None
) -> List[Dict[str, Any]]:
    """
    Get all ICPs for a data source
    
    Args:
        db: Database session
        data_source: Data source name
        pipeline_run_id: Optional pipeline run ID
    
    Returns:
        List of ICP summaries
    """
    # Convert data source name to ID
    data_source_id = get_data_source_id_by_name(db, data_source)
    if not data_source_id:
        return []
    
    icp_list = icps.get_all_icps(db, data_source_id, pipeline_run_id)
    
    return [
        {
            "id": icp.id,
            "category": icp.category,
            "workflow_id": icp.workflow_id or "",
            "personas_count": len(icp.personas) if icp.personas else 0,
            "enriched_insights": icp.enriched_insights,
            "data_source_id": icp.data_source_id,
            "pipeline_run_id": icp.pipeline_run_id,
            "persona_generation_source": getattr(icp, 'persona_generation_source', None),
            "created_at": icp.created_at.isoformat() if icp.created_at else None
        }
        for icp in icp_list
    ]


def get_data_sources_list(db: Session) -> List[Dict[str, Any]]:
    """
    Get list of all data sources with metadata
    
    Args:
        db: Database session
    
    Returns:
        List of data source details
    """
    from crud import data_sources as ds_crud
    
    all_ds = ds_crud.get_all_data_sources(db)
    return [
        {
            "name": ds.name,
            "display_name": ds.display_name,
            "id": ds.id,
            "total_buyers": ds.total_buyers,
            "total_revenue": float(ds.total_revenue) if ds.total_revenue else 0,
        }
        for ds in all_ds
    ]


def get_pipeline_runs_for_datasource(
    db: Session,
    data_source: str
) -> List[Dict[str, Any]]:
    """
    Get all pipeline runs for a data source
    
    Args:
        db: Database session
        data_source: Data source name
    
    Returns:
        List of pipeline run metadata
    """
    # Convert data source name to ID
    data_source_id = get_data_source_id_by_name(db, data_source)
    if not data_source_id:
        return []
    
    runs = icps.list_pipeline_runs(db, data_source_id)
    
    # Mark the latest run
    if runs:
        runs[0]["is_latest"] = True
    
    return runs


# ── Helper functions (moved from routes/icp.py) ─────────────────────────────


def extract_sports_affinity(enriched_insights: dict) -> dict:
    """
    Extract sport-related interests from enriched_insights.interests.top_interests.

    Case-insensitive: SPORTS_KEYWORDS are lowercase, interest keys may be Title Case.

    Args:
        enriched_insights: Enriched insights dict (segment or persona level)

    Returns:
        Dict of sport keywords → percentage strings
    """
    if not enriched_insights or "interests" not in enriched_insights:
        return {}
    top_interests = enriched_insights.get("interests", {}).get("top_interests", {})
    lower_map = {k.lower(): k for k in top_interests}
    result = {}
    for keyword in SPORTS_KEYWORDS:
        original_key = lower_map.get(keyword)
        if original_key:
            val = top_interests[original_key]
            result[original_key] = val.get("percentage", "0%") if isinstance(val, dict) else val
    return result


def resolve_persona_overlap(
    persona_overlap: Optional[dict],
    persona_name: str,
    fallback: list,
) -> list:
    """
    Resolve audience_overlap for a persona from icp_template.persona_overlap.

    persona_overlap column format:
        {"Persona A": {"Persona B": "33.2%", "Persona C": "12.5%"}}

    Transforms to list format:
        [{"persona_name": "Persona B", "overlap_percentage": 33.2}, ...]
    sorted descending by overlap_percentage.

    Falls back to the legacy per-persona audience_overlap list when absent.
    """
    if not persona_overlap or not isinstance(persona_overlap, dict):
        return fallback

    raw = persona_overlap.get(persona_name)
    if not raw or not isinstance(raw, dict):
        return fallback

    result = sorted(
        [
            {"persona_name": p, "overlap_percentage": round(float(str(v).rstrip("%")), 1)}
            for p, v in raw.items()
            if p != persona_name
        ],
        key=lambda x: x["overlap_percentage"],
        reverse=True,
    )
    return result if result else fallback


def normalize_persona_name(name: str) -> str:
    """Strip a persona name to lowercase alphanumeric for fuzzy matching."""
    if not name:
        return ""
    return re.sub(r"[^a-z0-9]", "", name.lower())


def get_segment_totals(db: Session, segment: str, data_source_id: int) -> dict:
    """
    Query real segment totals (purchases, revenue, unique buyers) directly
    from the buyers table. Returns zeros on failure.
    """
    from sqlalchemy import func, case
    from database import Buyer

    try:
        row = (
            db.query(
                func.count(Buyer.id).label("purchases"),
                func.coalesce(func.sum(Buyer.revenue), 0).label("revenue"),
                func.count(
                    func.distinct(
                        case(
                            (Buyer.person_id.isnot(None), Buyer.person_id),
                            else_=Buyer.email_address,
                        )
                    )
                ).label("buyers"),
            )
            .filter(
                func.lower(Buyer.category) == segment.lower(),
                Buyer.data_source_id == data_source_id,
                Buyer.date_purchased.isnot(None),
            )
            .first()
        )
        if row:
            return {
                "purchases": row.purchases or 0,
                "revenue": int(row.revenue) if row.revenue else 0,
                "buyers": row.buyers or 0,
            }
    except Exception as err:
        logger.warning("Segment totals query failed for '%s': %s", segment, err)

    return {"purchases": 0, "revenue": 0, "buyers": 0}


def get_unknown_metrics(
    db: Session,
    segment: str,
    data_source_id: int,
    personas_list: List[dict],
) -> dict:
    """
    Compute metrics for the 'Unknown' persona bucket.

    Tries live persona_list metrics first; falls back to weighted estimate
    if persona_list hasn't been populated yet.
    """
    all_metrics = buyers_crud.get_persona_metrics_live(db, segment, data_source_id)
    if not any(k != "Unknown" for k in all_metrics):
        all_metrics = buyers_crud.calculate_persona_metrics(
            db, segment, personas_list, data_source_id
        )
    return all_metrics.get("Unknown", {})


def generate_other_persona(category: str, personas: List[dict]) -> dict:
    """
    Generate an "Unknown" persona for customers who don't match identified personas.
    
    This persona represents the audience that couldn't be classified into any
    of the known personas, typically due to missing enrichment data.
    
    Args:
        category: Category name
        personas: List of identified personas
    
    Returns:
        Dict representing the "Unknown" persona
    """
    persona_names = [p.get("name", "Unknown") for p in personas]
    
    # Collect all traits from known personas (deduped by cluster_hash)
    all_traits = []
    seen_hashes = set()
    for persona in personas:
        for trait in persona.get("key_traits", []):
            cluster_hash = trait.get("cluster_hash")
            if cluster_hash and cluster_hash not in seen_hashes:
                all_traits.append(trait)
                seen_hashes.add(cluster_hash)
    
    # Combine expressions from all personas with OR logic
    reach_expressions, balanced_expressions, precision_expressions = [], [], []
    for persona in personas:
        expressions = persona.get("expressions", {})
        if expressions.get("reach"):
            reach_expressions.append(f"({expressions['reach']})")
        if expressions.get("balanced"):
            balanced_expressions.append(f"({expressions['balanced']})")
        if expressions.get("precision"):
            precision_expressions.append(f"({expressions['precision']})")
    
    combined_expressions = {
        "reach": " OR ".join(reach_expressions) if reach_expressions else "",
        "balanced": " OR ".join(balanced_expressions) if balanced_expressions else "",
        "precision": " OR ".join(precision_expressions) if precision_expressions else ""
    }
    
    # Generate description
    description = (
        f"Audience in {category} segment that doesn't belong to any of the "
        f"{len(persona_names)} identified personas: {', '.join(persona_names)}. "
        f"It represents purchases from customers where audience data could not be determined."
    )
    
    # Zero overlap with known personas
    audience_overlap = [
        {"persona_name": persona.get("name", "Unknown"), "overlap_percentage": 0}
        for persona in personas
    ]
    
    return {
        "name": "Unknown",
        "description": description,
        "key_traits": all_traits,
        "expressions": combined_expressions,
        "audience_overlap": audience_overlap
    }


# ── Response builders (moved from routes/icp.py) ─────────────────────────────
# These were originally private helpers in the route file but contain business
# logic (LLM insight generation, persona matching, messaging resolution) so
# they belong in the service layer.  Routes now call these directly.


def generate_and_cache_cluster_insights(
    db: Session,
    icp_orm,
    icp_data: dict,
    category: str,
) -> dict:
    """
    Generate missing LLM insights for clusters and cache results to DB.

    Iterates over clusters, exclusion_signals, and top_distinctive_traits.
    For any item missing an "insight" key, calls OpenAI to generate one and
    persists the updated JSON columns back to the icp_template row.

    Args:
        db: Database session
        icp_orm: Raw SQLAlchemy ICPTemplate object (mutable)
        icp_data: Serialised ICP dict (will be updated in-place)
        category: Category name (for logging)

    Returns:
        Updated icp_data dict with generated insights merged in
    """
    from sqlalchemy.orm.attributes import flag_modified
    from core.openai_client import generate_trait_insight

    clusters = list(icp_orm.clusters or [])
    icp_analysis = dict(icp_orm.icp_analysis or {})
    insights_generated = False

    for cluster in clusters:
        if not cluster.get("insight"):
            try:
                cluster["insight"] = generate_trait_insight(cluster)
                insights_generated = True
            except Exception:
                cluster["insight"] = f"Analysis pending for {cluster.get('name', '')}"

    for signal in icp_analysis.get("exclusion_signals", []):
        if not signal.get("insight"):
            try:
                signal["insight"] = generate_trait_insight(signal)
                insights_generated = True
            except Exception:
                signal["insight"] = f"Analysis pending for {signal.get('name', '')}"

    for trait in icp_analysis.get("top_distinctive_traits", []):
        if not trait.get("insight"):
            try:
                trait["insight"] = generate_trait_insight(trait)
                insights_generated = True
            except Exception:
                trait["insight"] = f"Analysis pending for {trait.get('name', '')}"

    if insights_generated:
        try:
            icp_orm.clusters = clusters
            icp_orm.icp_analysis = icp_analysis
            icp_orm.updated_at = datetime.utcnow()
            flag_modified(icp_orm, "clusters")
            flag_modified(icp_orm, "icp_analysis")
            db.commit()
        except Exception as cache_err:
            db.rollback()
            logger.warning("[%s] Failed to cache insights: %s", category, cache_err)

    icp_data["clusters"] = clusters
    icp_data["icp_analysis"] = icp_analysis
    return icp_data


def build_persona_filtered_response(
    icp_data: dict,
    icp_analysis_with_descriptions: dict,
    personas_with_unknown: list,
    persona_name: str,
    category: str,
    messaging_recommendations,
    cross_sell_likelihood: dict,
) -> dict:
    """
    Build the API response for a single-persona filtered ICP request.

    Finds the matching persona by fuzzy name comparison, extracts per-persona
    enriched insights and messaging, and returns a fully shaped response dict.

    Args:
        icp_data: Full serialised ICP dict
        icp_analysis_with_descriptions: ICP analysis with field descriptions injected
        personas_with_unknown: Full persona list including the Unknown persona
        persona_name: Requested persona name (from query param)
        category: Category name
        messaging_recommendations: Raw messaging_recommendations_data from ICP
        cross_sell_likelihood: Cross-sell likelihood dict

    Returns:
        Fully shaped single-persona response dict

    Raises:
        ValueError with descriptive message if persona not found
    """
    normalized_search = normalize_persona_name(persona_name)
    matching_persona = None
    for persona in personas_with_unknown:
        normalized = normalize_persona_name(persona.get("name", ""))
        if normalized_search in normalized or normalized in normalized_search:
            matching_persona = persona
            break

    if not matching_persona:
        available = [p.get("name", "Unknown") for p in personas_with_unknown]
        raise ValueError(
            f"Persona matching '{persona_name}' not found in category "
            f"'{category}'. Available personas: {', '.join(available)}"
        )

    # Filter messaging to this specific persona
    matched_name = matching_persona.get("name", "")
    persona_messaging = resolve_persona_messaging(messaging_recommendations, matched_name)

    # Persona-level enriched insights (fall back to segment-level)
    persona_enriched_insights = icp_data.get("persona_enriched_insights") or {}
    persona_insights = (
        persona_enriched_insights.get(matched_name) or icp_data.get("enriched_insights")
    )
    persona_sports_affinity = extract_sports_affinity(persona_insights or {})

    return {
        "category": icp_data.get("category"),
        "workflow_id": icp_data.get("workflow_id", ""),
        "csv_key": icp_data.get("csv_key", ""),
        "personas": [matching_persona],
        "clusters": icp_data.get("clusters", []),
        "icp_analysis": icp_analysis_with_descriptions,
        "detected_schema": icp_data.get("detected_schema"),
        "resolution_metrics": icp_data.get("resolution_metrics"),
        "enriched_insights": persona_insights,
        "enriched_insights_scope": (
            "persona" if persona_enriched_insights.get(matched_name) else "segment"
        ),
        "sports_affinity": persona_sports_affinity,
        "merchandise_affinity": icp_data.get("merchandise_affinity_data"),
        "food_beverage_affinity": icp_data.get("food_beverage_affinity_data"),
        "messaging_recommendations": persona_messaging,
        "cross_sell_likelihood": cross_sell_likelihood,
        "stadium_distance_data": icp_data.get("stadium_distance_data"),
        "audience_overlap": resolve_persona_overlap(
            icp_data.get("persona_overlap"),
            matched_name,
            matching_persona.get("audience_overlap", []),
        ),
        "market_context": icp_data.get("market_context"),
        "persona_generation_source": icp_data.get("persona_generation_source", "pipeline_run"),
        "created_at": icp_data.get("created_at"),
        "updated_at": icp_data.get("updated_at"),
    }


def resolve_persona_messaging(messaging_recommendations, persona_name: str):
    """
    Extract and format messaging recommendations for a single persona.

    Looks up the persona by name in the messaging_recommendations dict.
    Falls back to second key for Unknown, then to the full dict.
    Flattens message_flow list into {summary, stages} format.

    Args:
        messaging_recommendations: Raw messaging_recommendations_data from ICP
        persona_name: Name of the persona to extract messaging for

    Returns:
        Persona-specific messaging dict, or the full recommendations as fallback
    """
    if not messaging_recommendations or not isinstance(messaging_recommendations, dict):
        return messaging_recommendations

    persona_messaging = None
    for key in messaging_recommendations:
        if (
            isinstance(messaging_recommendations[key], dict)
            and "message_flow" in messaging_recommendations[key]
        ):
            persona_messaging = messaging_recommendations.get(persona_name)
            break

    # Fallback for Unknown persona — use second available key
    if not persona_messaging and persona_name == "Unknown":
        available_keys = list(messaging_recommendations.keys())
        if len(available_keys) >= 2:
            persona_messaging = messaging_recommendations.get(available_keys[1])

    # Final fallback: full recommendations dict
    if not persona_messaging:
        persona_messaging = messaging_recommendations

    # Flatten message_flow list → {summary, stages}
    if persona_messaging and "message_flow" in persona_messaging:
        flow = persona_messaging["message_flow"]
        if isinstance(flow, list):
            summary = " → ".join([stage.get("stage", "") for stage in flow])
            persona_messaging["message_flow"] = {"summary": summary, "stages": flow}

    return persona_messaging
