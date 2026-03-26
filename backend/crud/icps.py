"""
ICP Template CRUD operations
Simple functions for database access (replaces ICPTemplate CRUD from database_old.py)
Supports pipeline versioning and flexible filtering
"""
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import List, Optional, Dict, Any
from datetime import datetime
from database import ICPTemplate


def create_icp(db: Session, icp_data: Dict[str, Any]) -> ICPTemplate:
    """Create a new ICP template"""
    icp = ICPTemplate(**icp_data)
    db.add(icp)
    db.commit()
    db.refresh(icp)
    return icp


def get_icp_by_id(db: Session, icp_id: int) -> Optional[ICPTemplate]:
    """Get ICP by ID"""
    return db.query(ICPTemplate).filter(ICPTemplate.id == icp_id).first()


def get_latest_pipeline_run_id(db: Session, data_source_id: int) -> Optional[str]:
    """
    Get the most recent pipeline_run_id for a data source.
    Used to default to latest run when no run_id is specified.
    """
    row = db.query(ICPTemplate.pipeline_run_id).filter(
        ICPTemplate.data_source_id == data_source_id
    ).order_by(ICPTemplate.created_at.desc()).first()
    
    return row[0] if row else None


def get_icp_by_category(
    db: Session,
    data_source_id: int,
    category: str,
    pipeline_run_id: Optional[str] = None
) -> Optional[ICPTemplate]:
    """
    Get ICP template by category.
    If pipeline_run_id is None, automatically uses the latest run.
    """
    query = db.query(ICPTemplate).filter(
        ICPTemplate.data_source_id == data_source_id,
        func.lower(ICPTemplate.category) == category.lower()
    )

    if pipeline_run_id:
        # Caller explicitly requested a specific run — honour it exactly.
        query = query.filter(ICPTemplate.pipeline_run_id == pipeline_run_id)

    # Return the most recently created record for this category.
    # When no pipeline_run_id is given we search across ALL runs so that a
    # category that exists only in an older run is still found (consistent with
    # get_all_icps which also cross-run deduplicates by newest created_at).
    return query.order_by(ICPTemplate.created_at.desc()).first()


def get_all_icps(
    db: Session,
    data_source_id: int,
    pipeline_run_id: Optional[str] = None
) -> List[ICPTemplate]:
    """
    Get all ICP templates for a data source.

    - If ``pipeline_run_id`` is explicitly provided, only that run's ICPs are
      returned (unchanged behaviour for callers that pass a specific run ID).
    - If ``pipeline_run_id`` is None, ALL ICPs across ALL runs are returned,
      deduplicated by category name (case-insensitive): when two runs share the
      same category name the most recently created record wins.
    """
    if pipeline_run_id:
        # Caller asked for a specific run — return only those ICPs.
        return (
            db.query(ICPTemplate)
            .filter(
                ICPTemplate.data_source_id == data_source_id,
                ICPTemplate.pipeline_run_id == pipeline_run_id,
            )
            .all()
        )

    # No run filter: fetch ALL ICPs newest-first, then deduplicate by category.
    all_icps = (
        db.query(ICPTemplate)
        .filter(ICPTemplate.data_source_id == data_source_id)
        .order_by(ICPTemplate.created_at.desc())
        .all()
    )

    # First occurrence of each lowercased category name is the newest — keep it,
    # skip all older duplicates with the same name.
    seen: set = set()
    result: List[ICPTemplate] = []
    for icp in all_icps:
        key = (icp.category or "").lower().strip()
        if key not in seen:
            seen.add(key)
            result.append(icp)
    return result


def list_pipeline_runs(db: Session, data_source_id: int) -> List[Dict[str, Any]]:
    """
    Get all pipeline runs for a data source, newest first.
    Returns pipeline_run_id, run_at timestamp, and category count for each run.
    """
    rows = db.query(
        ICPTemplate.pipeline_run_id,
        func.min(ICPTemplate.created_at).label("run_at"),
        func.count(ICPTemplate.id).label("categories_count")
    ).filter(
        ICPTemplate.data_source_id == data_source_id
    ).group_by(
        ICPTemplate.pipeline_run_id
    ).order_by(
        func.min(ICPTemplate.created_at).desc()
    ).all()
    
    # Mark the latest run
    latest_run_id = get_latest_pipeline_run_id(db, data_source_id)
    
    return [
        {
            "pipeline_run_id": r.pipeline_run_id,
            "run_at": r.run_at.isoformat() if r.run_at else None,
            "categories_count": r.categories_count,
            "is_latest": r.pipeline_run_id == latest_run_id
        }
        for r in rows
    ]


def update_icp(
    db: Session,
    icp_id: int,
    **kwargs
) -> Optional[ICPTemplate]:
    """Update ICP template fields"""
    icp = get_icp_by_id(db, icp_id)
    if not icp:
        return None
    
    for key, value in kwargs.items():
        if hasattr(icp, key):
            setattr(icp, key, value)
    
    icp.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(icp)
    return icp


def update_icp_insights(
    db: Session,
    data_source_id: int,
    category: str,
    enriched_insights: Dict,
    pipeline_run_id: Optional[str] = None
) -> Optional[ICPTemplate]:
    """Update enriched insights for an ICP template"""
    icp = get_icp_by_category(db, data_source_id, category, pipeline_run_id)
    if not icp:
        return None
    
    icp.enriched_insights = enriched_insights
    icp.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(icp)
    return icp


def update_persona_metrics_cache(
    db: Session,
    data_source_id: int,
    category: str,
    persona_metrics: Dict,
    pipeline_run_id: Optional[str] = None
) -> Optional[ICPTemplate]:
    """Cache persona metrics (purchases, revenue, buyers) for an ICP"""
    icp = get_icp_by_category(db, data_source_id, category, pipeline_run_id)
    if not icp:
        return None
    
    icp.persona_metrics = persona_metrics
    icp.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(icp)
    return icp


def delete_icp(db: Session, icp_id: int) -> bool:
    """Delete an ICP template"""
    icp = get_icp_by_id(db, icp_id)
    if not icp:
        return False
    
    db.delete(icp)
    db.commit()
    return True


def delete_icps_by_pipeline_run(db: Session, data_source_id: int, pipeline_run_id: str) -> int:
    """Delete all ICPs for a specific pipeline run (returns count deleted)"""
    count = db.query(ICPTemplate).filter(
        ICPTemplate.data_source_id == data_source_id,
        ICPTemplate.pipeline_run_id == pipeline_run_id
    ).delete()
    db.commit()
    return count


def delete_icps_by_data_source(db: Session, data_source_id: int) -> int:
    """Delete all ICPs for a data source (returns count deleted)"""
    count = db.query(ICPTemplate).filter(
        ICPTemplate.data_source_id == data_source_id
    ).delete()
    db.commit()
    return count


def get_all_data_sources_from_icp(db: Session) -> List[Dict[str, Any]]:
    """
    Get all data sources that have ICP templates.
    Categories and ICP count are scoped to the latest pipeline run only.
    
    Optimised: 2 queries total (aggregate + category sweep).
    
    Returns:
        List of dicts: name, categories, icps_count, total_runs, latest_run_at
    """
    from collections import defaultdict
    from database import DataSource
    
    # Query 1: For each data_source_id, get latest run + total runs
    run_subq = (
        db.query(
            ICPTemplate.data_source_id.label("ds_id"),
            ICPTemplate.pipeline_run_id.label("run_id"),
            func.min(ICPTemplate.created_at).label("run_at"),
        )
        .group_by(ICPTemplate.data_source_id, ICPTemplate.pipeline_run_id)
        .subquery()
    )
    
    best_run_subq = (
        db.query(
            run_subq.c.ds_id,
            run_subq.c.run_id,
            run_subq.c.run_at,
        )
        .distinct(run_subq.c.ds_id)
        .order_by(run_subq.c.ds_id, run_subq.c.run_at.desc())
        .subquery()
    )
    
    run_count_subq = (
        db.query(
            ICPTemplate.data_source_id.label("ds_id"),
            func.count(ICPTemplate.pipeline_run_id.distinct()).label("total_runs"),
        )
        .group_by(ICPTemplate.data_source_id)
        .subquery()
    )
    
    agg_rows = (
        db.query(
            best_run_subq.c.ds_id,
            best_run_subq.c.run_id,
            best_run_subq.c.run_at,
            run_count_subq.c.total_runs,
        )
        .join(run_count_subq, run_count_subq.c.ds_id == best_run_subq.c.ds_id)
        .all()
    )
    
    if not agg_rows:
        return []
    
    source_meta = {
        row.ds_id: {
            "latest_run_id": row.run_id,
            "latest_run_at": row.run_at,
            "total_runs": row.total_runs,
        }
        for row in agg_rows
    }
    
    # Query 2: categories for latest runs
    latest_run_ids = [m["latest_run_id"] for m in source_meta.values() if m["latest_run_id"]]
    
    cat_rows = (
        db.query(ICPTemplate.data_source_id, ICPTemplate.category)
        .filter(ICPTemplate.pipeline_run_id.in_(latest_run_ids))
        .all()
    ) if latest_run_ids else []
    
    cats_by_source = defaultdict(list)
    for row in cat_rows:
        if row.category:
            cats_by_source[row.data_source_id].append(row.category)
    
    # Resolve data_source_id → name
    ds_ids = list(source_meta.keys())
    ds_rows = db.query(DataSource.id, DataSource.name).filter(DataSource.id.in_(ds_ids)).all()
    ds_name_map = {row.id: row.name for row in ds_rows}
    
    result = []
    for ds_id, meta in source_meta.items():
        categories = cats_by_source.get(ds_id, [])
        run_at = meta["latest_run_at"]
        result.append({
            "name": ds_name_map.get(ds_id, f"ds_{ds_id}"),
            "categories": categories,
            "icps_count": len(categories),
            "total_runs": meta["total_runs"],
            "latest_run_at": run_at.isoformat() if run_at else None,
        })
    
    return result
