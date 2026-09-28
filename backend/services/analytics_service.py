"""
Analytics Service
Business logic for revenue trend calculations.

Only get_revenue_trends() is used (by routes/analytics.py).
"""
from typing import Dict, Optional, Any
from datetime import datetime
from sqlalchemy.orm import Session
from crud import buyers
from crud.data_sources import get_data_source_id_by_name


def get_revenue_trends(
    db: Session,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    granularity: str = "weekly",
    category: Optional[str] = None,
    data_source: Optional[str] = None,
    persona: Optional[str] = None
) -> Dict[str, Any]:
    """
    Get revenue trends over time.

    Args:
        db: Database session
        start_date: Start date filter
        end_date: End date filter
        granularity: Time grouping ('daily', 'weekly', 'monthly')
        category: Category filter
        data_source: Data source name
        persona: Persona filter — restricts to buyers where persona_list contains
                 this persona name (JSONB @> containment).
                 Pass "all" to get per-persona breakdown with persona_names list.

    Returns:
        Revenue trend data with summary and time series
    """
    data_source_id = None
    if data_source:
        data_source_id = get_data_source_id_by_name(db, data_source)
        if not data_source_id:
            return {"trends": [], "summary": {}}

    return buyers.get_revenue_trends(
        db, start_date, end_date, granularity, category, data_source_id, persona
    )
