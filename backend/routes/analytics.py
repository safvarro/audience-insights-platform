"""
Analytics & Trends Routes
API endpoints for revenue trends and analytics
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import Optional
from datetime import datetime

from database import get_db
from routes.dependencies import get_data_source_header
from services import analytics_service


router = APIRouter(tags=["Analytics & Trends"])


@router.get("/trends/revenue")
def get_revenue_trends(
    start_date: Optional[str] = Query(None, description="Start date (YYYY-MM-DD)"),
    end_date: Optional[str] = Query(None, description="End date (YYYY-MM-DD)"),
    granularity: str = Query("weekly", description="'daily', 'weekly', or 'monthly'"),
    category: Optional[str] = Query(None, description="Filter by category/segment name"),
    persona: Optional[str] = Query(
        None,
        description=(
            "Filter by persona name. Returns trends only for buyers whose "
            "persona_list includes this persona. Uses the buyers.persona_list "
            "JSONB array set by the V2 pipeline persona scoring step. "
            "Pass 'all' to get a per-persona breakdown — the response will "
            "include a 'persona_names' list and each trend period will have "
            "a 'by_persona' dict with revenue/purchases per persona."
        )
    ),
    db: Session = Depends(get_db),
    data_source: str = Depends(get_data_source_header)
):
    """
    Get revenue trends over time with configurable date range and granularity.

    Returns time-series data with revenue and purchase counts per period,
    optionally broken down by category.

    **Persona filtering** (V2 pipeline):
    Pass `?persona=<name>` to restrict the trend data to buyers who qualify
    for that persona (i.e. the persona appears in `buyers.persona_list`).
    Can be combined with `?category=` for segment + persona slicing.
    """
    try:
        # Parse dates
        parsed_start = None
        parsed_end = None
        
        if start_date:
            try:
                parsed_start = datetime.strptime(start_date, "%Y-%m-%d")
            except ValueError:
                raise HTTPException(status_code=400, detail="Invalid start_date format. Use YYYY-MM-DD.")
        
        if end_date:
            try:
                parsed_end = datetime.strptime(end_date, "%Y-%m-%d")
            except ValueError:
                raise HTTPException(status_code=400, detail="Invalid end_date format. Use YYYY-MM-DD.")
        
        if granularity not in ("daily", "weekly", "monthly"):
            raise HTTPException(status_code=400, detail="granularity must be 'daily', 'weekly', or 'monthly'")
        
        result = analytics_service.get_revenue_trends(
            db=db,
            start_date=parsed_start,
            end_date=parsed_end,
            granularity=granularity,
            category=category,
            data_source=data_source,
            persona=persona
        )
        
        # Surface the active filters in the response for transparency
        if persona:
            result.setdefault("date_range", {})["persona_filter"] = persona
        
        return result
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
