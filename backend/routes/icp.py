"""
ICP Routes
API endpoints for ICP (Ideal Customer Profile) operations.

All business logic lives in services/icp_service.py.
This file handles HTTP concerns only: request parsing, status codes, response shaping.
"""
import logging
import traceback
from typing import Optional, List

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from database import get_db
from routes.dependencies import get_data_source_header
from routes.schemas import CategoryData
from services import icp_service
from crud import data_sources as ds_crud
from core.config import CLUSTER_FIELD_DESCRIPTIONS

logger = logging.getLogger(__name__)

router = APIRouter(tags=["ICP & Personas"])


# ============================================================
# CATEGORIES & DATA SOURCES
# ============================================================

@router.get("/categories")
def get_categories(
    db: Session = Depends(get_db),
    data_source: str = Depends(get_data_source_header),
    pipeline_run_id: Optional[str] = Query(None),
):
    """
    Get list of all categories (segments) for a data source.
    Returns category names, count, and persona counts per category.
    """
    try:
        icps = icp_service.get_all_icps_for_datasource(db, data_source, pipeline_run_id)
        details = {
            icp["category"]: icp.get("personas_count", 0)
            for icp in icps
        }
        return {
            "categories": list(details.keys()),
            "count": len(details),
            "details": details,
        }
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/data-sources")
def get_data_sources(db: Session = Depends(get_db)):
    """
    Get list of all available data sources.
    Returns data source names and total count.
    """
    try:
        ds_list = icp_service.get_data_sources_list(db)
        names = [ds["name"] for ds in ds_list]
        return {"names": names, "total_data_sources": len(names)}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


# ============================================================
# AUDIENCE
# ============================================================

@router.get("/audience", response_model=List[CategoryData])
def get_audience(
    category: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    data_source: str = Depends(get_data_source_header),
):
    """Get audience purchase counts and revenue by category."""
    from crud import buyers  # thin DB-only import for counts/revenues

    try:
        data_source_id = ds_crud.get_data_source_id_by_name(db, data_source)
        if not data_source_id:
            raise HTTPException(status_code=404, detail=f"Data source '{data_source}' not found")

        counts = buyers.get_buyer_count_by_category(db, data_source_id)
        revenues = buyers.get_buyer_revenue_by_category(db, data_source_id)

        if category and category.lower() != "all":
            matching = next(
                (cat for cat in counts if cat.lower() == category.lower()), None
            )
            if not matching:
                raise HTTPException(status_code=404, detail=f"Category '{category}' not found")
            return [CategoryData(
                name=matching,
                purchases=counts.get(matching, 0),
                revenue=revenues.get(matching, 0),
            )]

        result = [
            CategoryData(name=cat, purchases=counts[cat], revenue=revenues.get(cat, 0))
            for cat in counts
        ]
        result.sort(key=lambda x: x.purchases, reverse=True)
        return result

    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


# ============================================================
# PIPELINE RUNS
# ============================================================

@router.get("/pipeline-runs")
def get_pipeline_runs(
    db: Session = Depends(get_db),
    data_source: str = Depends(get_data_source_header),
):
    """List all pipeline runs for a data source, newest first."""
    try:
        runs = icp_service.get_pipeline_runs_for_datasource(db, data_source)
        return {"data_source": data_source, "total_runs": len(runs), "runs": runs}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


# ============================================================
# PERSONAS
# ============================================================

@router.get("/personas")
def get_personas(
    segment: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    data_source: str = Depends(get_data_source_header),
):
    """
    Get personas with live purchase and revenue data.
    Resolved records distributed across named personas; unresolved → "Unknown".

    Returns:
        With ?segment=: {"segment": str, "segment_totals": {...}, "personas": [...]}
        Without ?segment=: flat list of personas across all segments
    """
    try:
        if segment:
            return _build_segment_personas(db, segment, data_source)
        else:
            return _build_all_segment_personas(db, data_source)
    except HTTPException:
        raise
    except Exception as exc:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(exc))


def _build_segment_personas(db: Session, segment: str, data_source: str) -> dict:
    """Build persona response for a single segment."""
    result = icp_service.get_personas_with_metrics(db, segment, data_source)
    if not result.get("personas"):
        return {
            "segment": segment,
            "segment_totals": {"purchases": 0, "revenue": 0, "buyers": 0},
            "personas": [],
            "message": "No personas generated for this segment yet.",
        }

    personas_list = result["personas"]
    data_source_id = ds_crud.get_data_source_id_by_name(db, data_source)

    formatted = [
        {
            "name": persona.get("name", "Unknown"),
            "description": persona.get("description", ""),
            "audience": f"Audience {idx + 1}",
            "segment": segment,
            "purchases": persona.get("metrics", {}).get("purchases", 0),
            "revenue": persona.get("metrics", {}).get("revenue", 0),
            "buyers": persona.get("metrics", {}).get("buyers", 0),
            "avg_purchases_per_buyer": persona.get("metrics", {}).get("avg_purchases_per_buyer", 0),
        }
        for idx, persona in enumerate(personas_list)
    ]

    # Append Unknown persona only if it has actual purchases
    if data_source_id:
        unknown_metrics = icp_service.get_unknown_metrics(db, segment, data_source_id, personas_list)
        unknown_purchases = unknown_metrics.get("purchases", 0)
        if unknown_purchases > 0:
            unknown_persona = icp_service.generate_other_persona(segment, personas_list)
            formatted.append({
                "name": "Unknown",
                "description": unknown_persona.get("description", ""),
                "audience": f"Audience {len(personas_list) + 1}",
                "segment": segment,
                "purchases": unknown_purchases,
                "revenue": unknown_metrics.get("revenue", 0),
                "buyers": unknown_metrics.get("buyers", 0),
            })

    segment_totals = (
        icp_service.get_segment_totals(db, segment, data_source_id)
        if data_source_id
        else {"purchases": 0, "revenue": 0, "buyers": 0}
    )

    return {"segment": segment, "segment_totals": segment_totals, "personas": formatted}


def _build_all_segment_personas(db: Session, data_source: str) -> list:
    """Build persona response for all segments."""
    all_icps = icp_service.get_all_icps_for_datasource(db, data_source)
    if not all_icps:
        return {"personas": [], "message": "No personas found. Generate ICPs first."}

    result = []
    data_source_id = ds_crud.get_data_source_id_by_name(db, data_source)

    for icp_summary in all_icps:
        segment_name = icp_summary["category"]
        personas_result = icp_service.get_personas_with_metrics(db, segment_name, data_source)
        personas_list = personas_result.get("personas", [])

        for idx, persona in enumerate(personas_list):
            result.append({
                "name": persona.get("name", "Unknown"),
                "description": persona.get("description", ""),
                "audience": f"Audience {idx + 1}",
                "segment": segment_name,
                "purchases": persona.get("metrics", {}).get("purchases", 0),
                "revenue": persona.get("metrics", {}).get("revenue", 0),
                "buyers": persona.get("metrics", {}).get("buyers", 0),
                "avg_purchases_per_buyer": persona.get("metrics", {}).get("avg_purchases_per_buyer", 0),
            })

        # Append Unknown persona for this segment
        if personas_list and data_source_id:
            unknown_metrics = icp_service.get_unknown_metrics(
                db, segment_name, data_source_id, personas_list
            )
            unknown_purchases = unknown_metrics.get("purchases", 0)
            if unknown_purchases > 0:
                unknown_persona = icp_service.generate_other_persona(segment_name, personas_list)
                result.append({
                    "name": "Unknown",
                    "description": unknown_persona.get("description", ""),
                    "audience": f"Audience {len(personas_list) + 1}",
                    "segment": segment_name,
                    "purchases": unknown_purchases,
                    "revenue": unknown_metrics.get("revenue", 0),
                    "buyers": unknown_metrics.get("buyers", 0),
                })

    return result


# ============================================================
# ICP DETAILS  (Phase G — full enriched response)
# ============================================================

@router.get("/icp")
def get_icp(
    category: Optional[str] = Query(None),
    persona_name: Optional[str] = Query(None),
    pipeline_run_id: Optional[str] = Query(
        None, description="Filter by pipeline run ID. Defaults to the latest run."
    ),
    db: Session = Depends(get_db),
    data_source: str = Depends(get_data_source_header),
):
    """
    Get ICP data for a category.

    Fully enriched response (Phase G) includes:
    - personas (named + Unknown)
    - clusters with on-the-fly LLM insight generation (cached to DB)
    - icp_analysis with CLUSTER_FIELD_DESCRIPTIONS injected
    - cross_sell_likelihood
    - sports_affinity extracted from enriched_insights
    - stadium_distance_data, merchandise_affinity, food_beverage_affinity
    - messaging_recommendations (filtered per persona when ?persona_name= is given)
    - audience_overlap (when ?persona_name= is given)
    - market_context, enriched_insights, resolution_metrics, detected_schema
    """
    try:
        if persona_name and (not category or category.lower() == "all"):
            raise HTTPException(
                status_code=400,
                detail="Category must be specified when filtering by persona_name",
            )

        # ── List all ICPs ──────────────────────────────────────────
        if not category or category.lower() == "all":
            icps = icp_service.get_all_icps_for_datasource(db, data_source, pipeline_run_id)
            return [
                {
                    "category": icp["category"],
                    "workflow_id": icp.get("workflow_id", ""),
                    "created_at": icp.get("created_at"),
                    "has_enriched_insights": bool(icp.get("enriched_insights")),
                    "pipeline_run_id": icp.get("pipeline_run_id"),
                    "persona_generation_source": icp.get("persona_generation_source", "pipeline_run"),
                }
                for icp in icps
            ]

        # ── Single category ICP ────────────────────────────────────
        icp_data = icp_service.get_icp_details(db, category, data_source, pipeline_run_id)
        if not icp_data:
            raise HTTPException(
                status_code=404,
                detail=f"ICP template for category '{category}' not found",
            )

        data_source_id = ds_crud.get_data_source_id_by_name(db, data_source)
        icp_orm = icp_service.get_icp_orm(db, category, data_source, pipeline_run_id)

        # ── On-the-fly cluster insight generation + DB cache ───────
        if icp_orm:
            icp_data = icp_service.generate_and_cache_cluster_insights(db, icp_orm, icp_data, category)

        # ── Inject CLUSTER_FIELD_DESCRIPTIONS ──────────────────────
        icp_analysis_with_desc = {
            **(icp_data.get("icp_analysis") or {}),
            "top_distinctive_traits_descriptions": CLUSTER_FIELD_DESCRIPTIONS,
        }

        # ── Sports affinity ────────────────────────────────────────
        sports_affinity = icp_service.extract_sports_affinity(icp_data.get("enriched_insights", {}))

        # ── Cross-sell likelihood ──────────────────────────────────
        cross_sell_likelihood = icp_data.get("cross_sell_likelihood") or {}
        if data_source_id and not cross_sell_likelihood:
            from crud import buyers
            try:
                cross_sell_likelihood = buyers.get_cross_sell_likelihood(db, category, data_source_id)
            except Exception as err:
                logger.warning("[%s] cross_sell_likelihood failed: %s", category, err)

        # ── Build personas list (named + Unknown) ──────────────────
        personas_with_other = list(icp_data.get("personas", []))
        other_persona = icp_service.generate_other_persona(category, personas_with_other)
        personas_with_other.append(other_persona)

        messaging_recommendations = icp_data.get("messaging_recommendations_data")

        # ── persona_name filter ────────────────────────────────────
        if persona_name:
            # Delegate to service — raises ValueError if persona not found
            return icp_service.build_persona_filtered_response(
                icp_data, icp_analysis_with_desc, personas_with_other,
                persona_name, category, messaging_recommendations,
                cross_sell_likelihood,
            )

        # ── Full ICP response (no persona_name filter) ─────────────
        return {
            "category": icp_data.get("category"),
            "workflow_id": icp_data.get("workflow_id", ""),
            "csv_key": icp_data.get("csv_key", ""),
            "personas": personas_with_other,
            "clusters": icp_data.get("clusters", []),
            "icp_analysis": icp_analysis_with_desc,
            "detected_schema": icp_data.get("detected_schema"),
            "resolution_metrics": icp_data.get("resolution_metrics"),
            "enriched_insights": icp_data.get("enriched_insights"),
            "sports_affinity": sports_affinity,
            "merchandise_affinity": icp_data.get("merchandise_affinity_data"),
            "food_beverage_affinity": icp_data.get("food_beverage_affinity_data"),
            "messaging_recommendations": messaging_recommendations,
            "cross_sell_likelihood": cross_sell_likelihood,
            "stadium_distance_data": icp_data.get("stadium_distance_data"),
            "market_context": icp_data.get("market_context"),
            "persona_generation_source": icp_data.get("persona_generation_source", "pipeline_run"),
            "created_at": icp_data.get("created_at"),
            "updated_at": icp_data.get("updated_at"),
        }

    except HTTPException:
        raise
    except ValueError as val_err:
        # Raised by icp_service.build_persona_filtered_response when persona not found
        raise HTTPException(status_code=404, detail=str(val_err))
    except Exception as exc:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(exc))
