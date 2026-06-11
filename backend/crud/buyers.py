"""
Buyer CRUD operations
Simple functions for database access (replaces ZoomInfoData CRUD from database_old.py)
Supports flexible filtering - combine multiple filters at once!
"""
import json
import logging

from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import List, Optional, Dict, Any
from datetime import datetime
from database import Buyer
from core.config import DOMAIN_TO_DB_COLUMN

logger = logging.getLogger(__name__)


def create_buyer(db: Session, buyer_data: Dict[str, Any]) -> Buyer:
    """Create a new buyer"""
    buyer = Buyer(**buyer_data)
    db.add(buyer)
    db.commit()
    db.refresh(buyer)
    return buyer


def bulk_create_buyers(db: Session, buyers_data: List[Dict[str, Any]]) -> int:
    """Bulk create buyers and return count created"""
    buyer_objects = [Buyer(**data) for data in buyers_data]
    db.bulk_save_objects(buyer_objects)
    db.commit()
    return len(buyer_objects)


def get_buyer_by_id(db: Session, buyer_id: int) -> Optional[Buyer]:
    """Get buyer by ID"""
    return db.query(Buyer).filter(Buyer.id == buyer_id).first()


def get_buyers(
    db: Session,
    data_source_id: int,
    category: Optional[str] = None,
    is_resolved: Optional[bool] = None,
    person_id: Optional[str] = None,
    email_address: Optional[str] = None,
    company_name: Optional[str] = None,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    min_revenue: Optional[int] = None,
    max_revenue: Optional[int] = None,
    skip: int = 0,
    limit: int = 1000
) -> List[Buyer]:
    """
    Get buyers with flexible filtering - combine any filters you want!
    
    Examples:
        # Get all resolved buyers in a category
        get_buyers(db, ds_id, category="Season Ticket", is_resolved=True)
        
        # Get buyers by date range and revenue
        get_buyers(db, ds_id, start_date=start, end_date=end, min_revenue=1000)
        
        # Get all purchases for a specific person
        get_buyers(db, ds_id, person_id="ABC123")
        
        # Combine multiple filters
        get_buyers(db, ds_id, category="Suite Rental", is_resolved=True, 
                   start_date=start, company_name="Acme Corp")
    """
    query = db.query(Buyer).filter(Buyer.data_source_id == data_source_id)
    
    # Apply filters (all optional, combine as needed!)
    if category:
        query = query.filter(func.lower(Buyer.category) == category.lower())
    
    if is_resolved is not None:
        query = query.filter(Buyer.is_resolved == is_resolved)
    
    if person_id:
        query = query.filter(Buyer.person_id == person_id)
    
    if email_address:
        query = query.filter(func.lower(Buyer.email_address) == email_address.lower())
    
    if company_name:
        query = query.filter(func.lower(Buyer.company_name).like(f"%{company_name.lower()}%"))
    
    if start_date:
        query = query.filter(Buyer.date_purchased >= start_date)
    
    if end_date:
        query = query.filter(Buyer.date_purchased <= end_date)
    
    if min_revenue is not None:
        query = query.filter(Buyer.revenue >= min_revenue)
    
    if max_revenue is not None:
        query = query.filter(Buyer.revenue <= max_revenue)
    
    return query.offset(skip).limit(limit).all()


def get_buyer_count(
    db: Session,
    data_source_id: int,
    category: Optional[str] = None,
    is_resolved: Optional[bool] = None,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None
) -> int:
    """Get count of buyers with optional filters (same flexible approach)"""
    query = db.query(Buyer).filter(Buyer.data_source_id == data_source_id)
    
    if category:
        query = query.filter(func.lower(Buyer.category) == category.lower())
    
    if is_resolved is not None:
        query = query.filter(Buyer.is_resolved == is_resolved)
    
    if start_date:
        query = query.filter(Buyer.date_purchased >= start_date)
    
    if end_date:
        query = query.filter(Buyer.date_purchased <= end_date)
    
    return query.count()


def get_buyer_count_by_category(db: Session, data_source_id: int) -> Dict[str, int]:
    """Get count of buyers per category"""
    results = db.query(
        Buyer.category,
        func.count(Buyer.id).label('count')
    ).filter(
        Buyer.data_source_id == data_source_id
    ).group_by(Buyer.category).all()
    
    return {category: count for category, count in results if category}


def get_buyer_revenue_by_category(db: Session, data_source_id: int) -> Dict[str, int]:
    """Get total revenue per category"""
    results = db.query(
        Buyer.category,
        func.sum(Buyer.revenue).label('total_revenue')
    ).filter(
        Buyer.data_source_id == data_source_id
    ).group_by(Buyer.category).all()
    
    return {category: int(revenue) if revenue else 0 for category, revenue in results}


def get_buyer_count_total(db: Session, data_source_id: int) -> int:
    """Get total count of buyers for a data source"""
    return db.query(Buyer).filter(Buyer.data_source_id == data_source_id).count()


def get_buyer_revenue_total(db: Session, data_source_id: int) -> int:
    """Get total revenue for a data source"""
    total = db.query(func.sum(Buyer.revenue)).filter(
        Buyer.data_source_id == data_source_id
    ).scalar()
    return int(total) if total else 0


def update_buyer(
    db: Session,
    buyer_id: int,
    **kwargs
) -> Optional[Buyer]:
    """Update buyer fields"""
    buyer = get_buyer_by_id(db, buyer_id)
    if not buyer:
        return None
    
    for key, value in kwargs.items():
        if hasattr(buyer, key):
            setattr(buyer, key, value)
    
    db.commit()
    db.refresh(buyer)
    return buyer


def delete_buyer(db: Session, buyer_id: int) -> bool:
    """Delete a buyer"""
    buyer = get_buyer_by_id(db, buyer_id)
    if not buyer:
        return False
    
    db.delete(buyer)
    db.commit()
    return True


def delete_buyers_by_data_source(db: Session, data_source_id: int) -> int:
    """Delete all buyers for a data source (returns count deleted)"""
    count = db.query(Buyer).filter(Buyer.data_source_id == data_source_id).delete()
    db.commit()
    return count


def calculate_persona_metrics(
    db: Session,
    category: str,
    personas: List[Dict],
    data_source_id: int
) -> Dict[str, Dict[str, int]]:
    """
    Calculate live purchase and revenue metrics for personas based on buyer data.
    
    Strategy:
    - Resolved records (is_resolved=TRUE): Weighted distribution across personas
    - Unresolved records (is_resolved=FALSE): All go to "Unknown" persona
    
    Weighting (for resolved):
    - Persona 1: 40%
    - Persona 2: 30%
    - Persona 3: 20%
    - Remaining personas: Split remaining 10%
    
    Args:
        db: Database session
        category: Category to calculate metrics for
        personas: List of persona dictionaries
        data_source_id: Data source ID
    
    Returns:
        Dict mapping persona names to {"purchases": int, "revenue": int, "buyers": int, "avg_purchases_per_buyer": float}
        Includes "Unknown" persona for unresolved records
    """
    from sqlalchemy import case
    
    # Get total counts, revenue, and unique buyers by resolution status
    # RESOLVED: Trust is_resolved=TRUE flag, use person_id OR email_address for buyer counting
    # NOTE: date_purchased.isnot(None) — only count rows that have an actual purchase date
    resolved_data = db.query(
        func.count(Buyer.id).label('count'),
        func.sum(Buyer.revenue).label('revenue'),
        func.count(func.distinct(
            case(
                (Buyer.person_id.isnot(None), Buyer.person_id),
                else_=Buyer.email_address
            )
        )).label('unique_buyers')
    ).filter(
        func.lower(Buyer.category) == category.lower(),
        Buyer.data_source_id == data_source_id,
        Buyer.is_resolved == True,
        Buyer.date_purchased.isnot(None)
    ).first()

    # UNRESOLVED: All records with is_resolved=FALSE and a real purchase date.
    # NOTE: We do NOT filter by email_address here 

    unresolved_data = db.query(
        func.count(Buyer.id).label('count'),
        func.sum(Buyer.revenue).label('revenue'),
        func.count(func.distinct(Buyer.email_address)).label('unique_buyers')
    ).filter(
        func.lower(Buyer.category) == category.lower(),
        Buyer.data_source_id == data_source_id,
        Buyer.is_resolved == False,
        Buyer.date_purchased.isnot(None)
    ).first()
    
    resolved_count = resolved_data.count if resolved_data.count else 0
    resolved_revenue = int(resolved_data.revenue) if resolved_data.revenue else 0
    resolved_buyers = resolved_data.unique_buyers if resolved_data.unique_buyers else 0
    
    unresolved_count = unresolved_data.count if unresolved_data.count else 0
    unresolved_revenue = int(unresolved_data.revenue) if unresolved_data.revenue else 0
    unresolved_buyers = unresolved_data.unique_buyers if unresolved_data.unique_buyers else 0
    
    # Initialize result dict
    metrics = {}
    
    # Distribute resolved purchases, revenue, and buyers across personas with weighting
    if resolved_count > 0 and len(personas) > 0:
        # Define raw weights for top personas
        raw_weights = [0.40, 0.30, 0.20]  # Top 3 personas get 40%, 30%, 20%
        
        # Build weight list for all personas
        all_weights = []
        for idx in range(len(personas)):
            if idx < len(raw_weights):
                all_weights.append(raw_weights[idx])
            else:
                # Remaining personas split the leftover 10%
                remaining_personas = len(personas) - len(raw_weights)
                all_weights.append(0.10 / remaining_personas if remaining_personas > 0 else 0)
        
        # BUGFIX: Normalize weights to sum to exactly 1.0
        total_weight = sum(all_weights)
        if total_weight > 0:
            all_weights = [w / total_weight for w in all_weights]
        
        # Calculate average revenue per purchase for this category
        avg_revenue_per_purchase = resolved_revenue / resolved_count if resolved_count > 0 else 0
        
        for idx, persona in enumerate(personas):
            persona_name = persona.get("name", f"Persona {idx + 1}")
            weight = all_weights[idx] if idx < len(all_weights) else 0
            
            # BUGFIX: Use round() instead of int() to prevent truncation drift
            persona_purchases = round(resolved_count * weight)
            persona_revenue = round(persona_purchases * avg_revenue_per_purchase)
            persona_buyers = round(resolved_buyers * weight)
            
            # Calculate average purchases per buyer
            avg_purchases_per_buyer = round(persona_purchases / persona_buyers, 2) if persona_buyers > 0 else 0
            
            metrics[persona_name] = {
                "purchases": persona_purchases,
                "revenue": persona_revenue,
                "buyers": persona_buyers,
                "avg_purchases_per_buyer": avg_purchases_per_buyer
            }
    
    # Add "Unknown" persona for all unresolved records
    if unresolved_count > 0:
        avg_purchases_per_buyer_unknown = round(unresolved_count / unresolved_buyers, 2) if unresolved_buyers > 0 else 0
        
        metrics["Unknown"] = {
            "purchases": unresolved_count,
            "revenue": unresolved_revenue,
            "buyers": unresolved_buyers,
            "avg_purchases_per_buyer": avg_purchases_per_buyer_unknown
        }
    
    return metrics


def get_persona_metrics_live(
    db: Session,
    category: str,
    data_source_id: int
) -> Dict[str, Dict[str, Any]]:
    """
    Live persona metrics using buyers.persona_list JSONB column.

    Named personas  → aggregate rows where persona_list @> '["name"]'
                      via jsonb_array_elements_text expansion.
    Unknown persona → keep existing is_resolved=False logic unchanged.

    Falls back gracefully: returns {} for named personas when persona_list
    has not been populated yet (caller should fall back to calculate_persona_metrics).
    """
    from sqlalchemy import text, case

    # ── Named persona metrics via persona_list ────────────────────────────
    sql = text("""
        SELECT
            jsonb_array_elements_text(persona_list)                         AS persona_name,
            COUNT(*)                                                         AS purchases,
            COALESCE(SUM(revenue), 0)                                        AS revenue,
            COUNT(DISTINCT COALESCE(person_id, email_address))               AS unique_buyers
        FROM buyers
        WHERE LOWER(category) = LOWER(:category)
          AND data_source_id  = :data_source_id
          AND persona_list IS NOT NULL
          AND jsonb_typeof(persona_list) = 'array'
          AND date_purchased IS NOT NULL
        GROUP BY persona_name
    """)
    rows = db.execute(sql, {"category": category, "data_source_id": data_source_id}).fetchall()

    metrics: Dict[str, Any] = {}
    for row in rows:
        purchases     = int(row.purchases)
        revenue       = int(row.revenue)
        unique_buyers = int(row.unique_buyers)
        metrics[row.persona_name] = {
            "purchases": purchases,
            "revenue": revenue,
            "buyers": unique_buyers,
            "avg_purchases_per_buyer": round(purchases / unique_buyers, 2) if unique_buyers > 0 else 0,
        }

    # ── Unknown persona — keep the existing is_resolved=False approach ────
    unresolved_data = db.query(
        func.count(Buyer.id).label('count'),
        func.sum(Buyer.revenue).label('revenue'),
        func.count(func.distinct(Buyer.email_address)).label('unique_buyers')
    ).filter(
        func.lower(Buyer.category) == category.lower(),
        Buyer.data_source_id == data_source_id,
        Buyer.is_resolved == False,
        Buyer.date_purchased.isnot(None)
    ).first()

    unresolved_count   = unresolved_data.count        if unresolved_data.count   else 0
    unresolved_revenue = int(unresolved_data.revenue) if unresolved_data.revenue else 0
    unresolved_buyers  = unresolved_data.unique_buyers if unresolved_data.unique_buyers else 0

    if unresolved_count > 0:
        metrics["Unknown"] = {
            "purchases": unresolved_count,
            "revenue": unresolved_revenue,
            "buyers": unresolved_buyers,
            "avg_purchases_per_buyer": round(unresolved_count / unresolved_buyers, 2)
                if unresolved_buyers > 0 else 0,
        }

    return metrics


def get_upsell_likelihood(
    db: Session,
    category: str,
    data_source_id: Optional[int] = None
) -> Dict[str, str]:
    """
    Calculate upsell likelihood - % of customers in this category also purchasing HIGHER-TIER categories.
    Uses category column + person_id overlap (adapted for new schema without boolean columns).
    
    Category Hierarchy (lowest to highest):
    1. Single Game → can upsell to: Season Ticket, Suite Rental, Suite Lease, Corporate Sponsor
    2. Season Ticket → can upsell to: Suite Rental, Suite Lease, Corporate Sponsor
    3. Suite Rental → can upsell to: Suite Lease, Corporate Sponsor
    4. Suite Lease → can upsell to: Corporate Sponsor
    5. Corporate Sponsor → no upsells (highest tier)
    
    Returns:
        Dict mapping ALL HIGHER-TIER category names to percentage strings (including "0%")
    """
    CATEGORY_HIERARCHY = {
        "Single Game": 1,
        "Season Ticket": 2,
        "Suite Rental": 3,
        "Suite Lease": 4,
        "Corporate Sponsor": 5
    }
    
    primary_rank = CATEGORY_HIERARCHY.get(category, 0)
    if not primary_rank:
        return {}
    
    # Get total count of buyers in this category
    count_query = db.query(func.count(Buyer.id)).filter(
        func.lower(Buyer.category) == category.lower()
    )
    if data_source_id:
        count_query = count_query.filter(Buyer.data_source_id == data_source_id)
    total_in_category = count_query.scalar()
    
    if not total_in_category or total_in_category == 0:
        return {}
    
    # Get person_ids in primary category
    pid_query = db.query(Buyer.person_id).filter(
        func.lower(Buyer.category) == category.lower(),
        Buyer.person_id.isnot(None)
    )
    if data_source_id:
        pid_query = pid_query.filter(Buyer.data_source_id == data_source_id)
    person_ids_in_category = {row[0] for row in pid_query.all()}
    
    upsell_data = {}
    for cat_name, rank in CATEGORY_HIERARCHY.items():
        if rank <= primary_rank:
            continue  # Only higher-tier
        
        if not person_ids_in_category:
            upsell_data[cat_name] = "0%"
            continue
        
        # Count overlap
        overlap_query = db.query(func.count(Buyer.id.distinct())).filter(
            func.lower(Buyer.category) == cat_name.lower(),
            Buyer.person_id.in_(person_ids_in_category)
        )
        if data_source_id:
            overlap_query = overlap_query.filter(Buyer.data_source_id == data_source_id)
        overlap_count = overlap_query.scalar()
        
        if overlap_count and overlap_count > 0:
            percentage = (overlap_count / total_in_category) * 100
            upsell_data[cat_name] = f"{percentage:.1f}%"
        else:
            upsell_data[cat_name] = "0%"
    
    return upsell_data


def get_cross_sell_likelihood(
    db: Session,
    category: str,
    data_source_id: Optional[int] = None
) -> Dict[str, str]:
    """
    Calculate cross-sell likelihood - % of customers in this category also purchasing OTHER categories.
    Works for ANY data source, dynamically discovers all categories from the database.
    
    Returns:
        Dict mapping ALL OTHER category names to percentage strings (including "0%"),
        sorted by percentage descending.
    """
    # Get total count
    count_query = db.query(func.count(Buyer.id)).filter(
        Buyer.category == category
    )
    if data_source_id:
        count_query = count_query.filter(Buyer.data_source_id == data_source_id)
    total_in_category = count_query.scalar()
    
    if not total_in_category or total_in_category == 0:
        return {}
    
    # Get person_ids in primary category
    pid_query = db.query(Buyer.person_id).filter(
        Buyer.category == category,
        Buyer.person_id.isnot(None)
    )
    if data_source_id:
        pid_query = pid_query.filter(Buyer.data_source_id == data_source_id)
    person_ids_in_category = {row[0] for row in pid_query.all()}
    
    # Get all distinct categories
    cats_query = db.query(Buyer.category).distinct()
    if data_source_id:
        cats_query = cats_query.filter(Buyer.data_source_id == data_source_id)
    all_categories = [row[0] for row in cats_query.all() if row[0] and row[0] != category]
    
    if not person_ids_in_category:
        return {cat: "0%" for cat in sorted(all_categories)}
    
    cross_sell_data = {}
    for other_category in all_categories:
        overlap_query = db.query(func.count(Buyer.id.distinct())).filter(
            Buyer.category == other_category,
            Buyer.person_id.in_(person_ids_in_category)
        )
        if data_source_id:
            overlap_query = overlap_query.filter(Buyer.data_source_id == data_source_id)
        overlap_count = overlap_query.scalar()
        
        if overlap_count and overlap_count > 0:
            percentage = (overlap_count / total_in_category) * 100
            cross_sell_data[other_category] = f"{percentage:.1f}%"
        else:
            cross_sell_data[other_category] = "0%"
    
    # Sort by percentage descending
    return dict(sorted(
        cross_sell_data.items(),
        key=lambda x: float(x[1].rstrip('%')),
        reverse=True
    ))


def get_revenue_trends(
    db: Session,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    granularity: str = "weekly",
    category: Optional[str] = None,
    data_source_id: Optional[int] = None,
    persona: Optional[str] = None
) -> Dict[str, Any]:
    """
    Get revenue trends over time with configurable date range and granularity.
    
    Args:
        db: Database session
        start_date: Start date for filtering
        end_date: End date for filtering
        granularity: Time grouping - 'daily', 'weekly', or 'monthly'
        category: Filter by specific category
        data_source_id: Filter by data source ID
        persona: Filter by persona name — matches buyers where persona_list contains
                 the given persona (JSONB @> containment check on buyers.persona_list).
                 Special value ``"all"`` returns a per-persona breakdown (``by_persona``
                 dict on each trend period) with a ``persona_names`` list in the
                 top-level response so the UI can render one line per persona.
    
    Returns:
        Dict with date_range, summary, and trends time-series data.
        When persona="all", each trend period includes ``by_persona`` and the
        top-level response includes ``persona_names``.
    """
    import json as _json
    from collections import defaultdict
    from datetime import timedelta

    # ── persona="all" → per-persona breakdown ─────────────────────────────
    if persona and persona.lower() == "all":
        return get_revenue_trends_all_personas(
            db, start_date, end_date, granularity, category, data_source_id
        )
    
    # Build base query
    query = db.query(
        Buyer.date_purchased,
        Buyer.category,
        Buyer.revenue
    ).filter(Buyer.date_purchased.isnot(None))
    
    if data_source_id:
        query = query.filter(Buyer.data_source_id == data_source_id)
    if category:
        query = query.filter(func.lower(Buyer.category) == category.lower())
    if start_date:
        query = query.filter(Buyer.date_purchased >= start_date)
    if end_date:
        query = query.filter(Buyer.date_purchased <= end_date)
    if persona:
        # Filter buyers whose persona_list JSONB array contains the requested persona.
        # PostgreSQL @> operator: persona_list @> '["persona_name"]'::jsonb
        query = query.filter(
            Buyer.persona_list.op('@>')(_json.dumps([persona]))
        )
    
    records = query.all()
    
    if not records:
        return {
            "date_range": {
                "start": start_date.date().isoformat() if start_date else None,
                "end": end_date.date().isoformat() if end_date else None,
                "granularity": granularity,
                "category_filter": category
            },
            "summary": {
                "total_revenue": 0, "total_purchases": 0,
                "avg_revenue_per_purchase": 0, "categories_count": 0, "periods_count": 0
            },
            "trends": []
        }
    
    def get_period_key(dt):
        if granularity == "daily":
            return dt.date().isoformat()
        elif granularity == "monthly":
            return dt.strftime("%Y-%m")
        else:
            return dt.strftime("%Y-W%W")
    
    def get_period_bounds(period_key):
        if granularity == "daily":
            date = datetime.strptime(period_key, "%Y-%m-%d").date()
            return date, date
        elif granularity == "monthly":
            date = datetime.strptime(period_key, "%Y-%m")
            if date.month == 12:
                next_month = date.replace(year=date.year + 1, month=1, day=1)
            else:
                next_month = date.replace(month=date.month + 1, day=1)
            last_day = (next_month - timedelta(days=1)).date()
            return date.date(), last_day
        else:
            year, week = period_key.split('-W')
            first_day = datetime.strptime(f"{year}-W{week}-1", "%Y-W%W-%w").date()
            last_day = first_day + timedelta(days=6)
            return first_day, last_day
    
    periods = defaultdict(lambda: {
        "total_revenue": 0, "total_purchases": 0,
        "categories": defaultdict(lambda: {"revenue": 0, "purchases": 0})
    })
    all_categories = set()
    
    for record in records:
        period_key = get_period_key(record.date_purchased)
        cat = record.category or "Unknown"
        rev = float(record.revenue) if record.revenue else 0
        periods[period_key]["total_revenue"] += rev
        periods[period_key]["total_purchases"] += 1
        periods[period_key]["categories"][cat]["revenue"] += rev
        periods[period_key]["categories"][cat]["purchases"] += 1
        all_categories.add(cat)
    
    trends = []
    for period_key in sorted(periods.keys()):
        period_data = periods[period_key]
        start, end = get_period_bounds(period_key)
        trend_item = {
            "period": period_key,
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
            "total_revenue": round(period_data["total_revenue"], 2),
            "total_purchases": period_data["total_purchases"],
            "avg_revenue_per_purchase": round(
                period_data["total_revenue"] / period_data["total_purchases"], 2
            ) if period_data["total_purchases"] > 0 else 0
        }
        if not category:
            by_category = {}
            for cat, cat_data in period_data["categories"].items():
                by_category[cat] = {
                    "revenue": round(cat_data["revenue"], 2),
                    "purchases": cat_data["purchases"],
                    "avg_per_purchase": round(
                        cat_data["revenue"] / cat_data["purchases"], 2
                    ) if cat_data["purchases"] > 0 else 0
                }
            trend_item["by_category"] = by_category
        trends.append(trend_item)
    
    total_revenue = sum(p["total_revenue"] for p in periods.values())
    total_purchases = sum(p["total_purchases"] for p in periods.values())
    actual_start = min(r.date_purchased for r in records).date()
    actual_end = max(r.date_purchased for r in records).date()
    
    return {
        "date_range": {
            "start": (start_date.date() if start_date else actual_start).isoformat(),
            "end": (end_date.date() if end_date else actual_end).isoformat(),
            "granularity": granularity,
            "category_filter": category
        },
        "summary": {
            "total_revenue": round(total_revenue, 2),
            "total_purchases": total_purchases,
            "avg_revenue_per_purchase": round(total_revenue / total_purchases, 2) if total_purchases > 0 else 0,
            "categories_count": len(all_categories) if not category else 1,
            "periods_count": len(trends)
        },
        "trends": trends
    }


def get_revenue_trends_all_personas(
    db: Session,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    granularity: str = "weekly",
    category: Optional[str] = None,
    data_source_id: Optional[int] = None,
) -> Dict[str, Any]:
    """Internal helper: return revenue trends broken down by every persona.

    Each buyer may belong to multiple personas (``persona_list`` JSONB array).
    The buyer's revenue is attributed to **each** persona it belongs to so that
    persona-level lines show the full revenue picture for that persona's audience.

    Returns the standard trends envelope **plus**:
    * ``persona_names`` — ordered list of persona names (by total revenue desc,
      with "Unknown" always last) so the frontend can assign deterministic
      colors that match the donut chart.
    * ``by_persona`` dict on every trend period item.
    """
    import json as _json
    from collections import defaultdict
    from datetime import timedelta

    # Fetch buyers that have persona_list populated
    query = db.query(
        Buyer.date_purchased,
        Buyer.category,
        Buyer.revenue,
        Buyer.persona_list,
        Buyer.is_resolved,
    ).filter(Buyer.date_purchased.isnot(None))

    if data_source_id:
        query = query.filter(Buyer.data_source_id == data_source_id)
    if category:
        query = query.filter(func.lower(Buyer.category) == category.lower())
    if start_date:
        query = query.filter(Buyer.date_purchased >= start_date)
    if end_date:
        query = query.filter(Buyer.date_purchased <= end_date)

    records = query.all()

    if not records:
        return {
            "date_range": {
                "start": start_date.date().isoformat() if start_date else None,
                "end": end_date.date().isoformat() if end_date else None,
                "granularity": granularity,
                "category_filter": category,
                "persona_filter": "all",
            },
            "persona_names": [],
            "summary": {
                "total_revenue": 0, "total_purchases": 0,
                "avg_revenue_per_purchase": 0, "categories_count": 0, "periods_count": 0,
            },
            "trends": [],
        }

    # ── Period helpers ─────────────────────────────────────────────────────
    def get_period_key(dt):
        if granularity == "daily":
            return dt.date().isoformat()
        elif granularity == "monthly":
            return dt.strftime("%Y-%m")
        else:
            return dt.strftime("%Y-W%W")

    def get_period_bounds(period_key):
        if granularity == "daily":
            date = datetime.strptime(period_key, "%Y-%m-%d").date()
            return date, date
        elif granularity == "monthly":
            date = datetime.strptime(period_key, "%Y-%m")
            if date.month == 12:
                next_month = date.replace(year=date.year + 1, month=1, day=1)
            else:
                next_month = date.replace(month=date.month + 1, day=1)
            last_day = (next_month - timedelta(days=1)).date()
            return date.date(), last_day
        else:
            year, week = period_key.split('-W')
            first_day = datetime.strptime(f"{year}-W{week}-1", "%Y-W%W-%w").date()
            last_day = first_day + timedelta(days=6)
            return first_day, last_day

    # ── Accumulate per-period, per-persona ────────────────────────────────
    periods: Dict[str, Dict[str, Any]] = defaultdict(lambda: {
        "total_revenue": 0,
        "total_purchases": 0,
        "personas": defaultdict(lambda: {"revenue": 0, "purchases": 0}),
    })
    persona_totals: Dict[str, float] = defaultdict(float)  # for ordering
    all_categories: set = set()

    for record in records:
        period_key = get_period_key(record.date_purchased)
        rev = float(record.revenue) if record.revenue else 0
        cat = record.category or "Unknown"
        all_categories.add(cat)

        periods[period_key]["total_revenue"] += rev
        periods[period_key]["total_purchases"] += 1

        # Expand persona_list → attribute to each persona
        persona_names = _extract_persona_names(record.persona_list)
        if not persona_names:
            # Buyer has no persona_list → goes to "Unknown"
            persona_names = ["Unknown"]

        for pname in persona_names:
            periods[period_key]["personas"][pname]["revenue"] += rev
            periods[period_key]["personas"][pname]["purchases"] += 1
            persona_totals[pname] += rev

    # ── Build ordered persona_names list (match donut chart ordering) ─────
    # Sort by total revenue descending, Unknown always last
    ordered_persona_names = sorted(
        [p for p in persona_totals if p != "Unknown"],
        key=lambda p: persona_totals[p],
        reverse=True,
    )
    if "Unknown" in persona_totals:
        ordered_persona_names.append("Unknown")

    # ── Build trend items ─────────────────────────────────────────────────
    trends = []
    for period_key in sorted(periods.keys()):
        pd = periods[period_key]
        start, end = get_period_bounds(period_key)
        by_persona = {}
        for pname in ordered_persona_names:
            pdata = pd["personas"].get(pname, {"revenue": 0, "purchases": 0})
            by_persona[pname] = {
                "revenue": round(pdata["revenue"], 2),
                "purchases": pdata["purchases"],
                "avg_per_purchase": round(
                    pdata["revenue"] / pdata["purchases"], 2
                ) if pdata["purchases"] > 0 else 0,
            }
        trends.append({
            "period": period_key,
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
            "total_revenue": round(pd["total_revenue"], 2),
            "total_purchases": pd["total_purchases"],
            "avg_revenue_per_purchase": round(
                pd["total_revenue"] / pd["total_purchases"], 2
            ) if pd["total_purchases"] > 0 else 0,
            "by_persona": by_persona,
        })

    total_revenue = sum(p["total_revenue"] for p in periods.values())
    total_purchases = sum(p["total_purchases"] for p in periods.values())
    actual_start = min(r.date_purchased for r in records).date()
    actual_end = max(r.date_purchased for r in records).date()

    return {
        "date_range": {
            "start": (start_date.date() if start_date else actual_start).isoformat(),
            "end": (end_date.date() if end_date else actual_end).isoformat(),
            "granularity": granularity,
            "category_filter": category,
            "persona_filter": "all",
        },
        "persona_names": ordered_persona_names,
        "summary": {
            "total_revenue": round(total_revenue, 2),
            "total_purchases": total_purchases,
            "avg_revenue_per_purchase": round(
                total_revenue / total_purchases, 2
            ) if total_purchases > 0 else 0,
            "categories_count": len(all_categories) if not category else 1,
            "periods_count": len(trends),
        },
        "trends": trends,
    }


def _extract_persona_names(persona_list_val) -> List[str]:
    """Safely extract a list of persona name strings from a persona_list column value.

    The column is JSONB so SQLAlchemy may return a Python list, a JSON string,
    or None.
    """
    if persona_list_val is None:
        return []
    if isinstance(persona_list_val, list):
        return [str(p) for p in persona_list_val if p]
    if isinstance(persona_list_val, str):
        try:
            parsed = json.loads(persona_list_val)
            if isinstance(parsed, list):
                return [str(p) for p in parsed if p]
        except (json.JSONDecodeError, TypeError):
            pass
    return []


# ============================================================
# HISTORICAL DATA — RECONSTRUCT DATAFRAME FROM DB BUYERS
# ============================================================

def _ensure_json_string(val) -> Optional[str]:
    """Convert a JSONB column value (dict, str, or None) to a JSON string.

    After the double-encoding fix, JSONB columns return Python dicts.
    The scoring / enrichment functions expect the DataFrame columns to
    contain JSON *strings* (same as CSV cells), so we re-serialize here.

    Also handles legacy double-encoded data: if the DB still returns a
    Python string (pre-migration), pass it through unchanged.
    """
    if val is None:
        return None
    if isinstance(val, dict):
        return json.dumps(val)
    if isinstance(val, list):
        return json.dumps(val)
    if isinstance(val, str):
        return val          # already a JSON string (legacy or pre-migration)
    return str(val)


def load_buyers_as_dataframe(
    db: Session,
    data_source_id: int,
    category: Optional[str] = None,
    resolved_only: bool = False,
) -> "pd.DataFrame":
    """Load existing buyers from the DB into a DataFrame with the same column
    layout as the enriched CSV the pipeline produces.

    This allows the pipeline to combine historical DB buyers with a newly
    enriched CSV before running per-category analysis (trait grouping, lift
    calculation, persona scoring, etc.).

    Column mapping:
      DB  Buyer.person_id     → DF '_entity_id'
      DB  Buyer.quality_score → DF '_match_score'
      DB  Buyer.<domain>_data → DF '_<domain>'   (as JSON string)
      DB  Buyer.category      → DF '_category'

    Args:
        db: Database session
        data_source_id: Filter by data source
        category: Filter by a single category (optional)
        resolved_only: If True, only load resolved buyers (is_resolved=True)

    Returns:
        pandas DataFrame with enrichment columns matching the enriched CSV
        format (_demographic, _financial, _affinity, etc.)
    """
    import pandas as pd

    query = db.query(Buyer).filter(Buyer.data_source_id == data_source_id)

    if category:
        query = query.filter(func.lower(Buyer.category) == category.lower())

    if resolved_only:
        query = query.filter(Buyer.is_resolved == True)

    rows = query.all()
    if not rows:
        logger.info(f"[load_buyers_as_dataframe] No buyers found for data_source_id={data_source_id}")
        return pd.DataFrame()

    records = []
    for b in rows:
        rec = {
            '_entity_id': b.person_id,
            '_match_score': b.quality_score,
            '_category': b.category,
            '_source': 'db_historical',        # marker so we know origin
            'email_address': b.email_address,
            'mobile_phone': b.mobile_phone,
            'first_name': b.first_name,
            'last_name': b.last_name,
            'revenue': b.revenue,
            'date_purchased': b.date_purchased,
            'lead_source': b.lead_source,
        }
        # Domain enrichment → CSV-style column names (_demographic, _affinity, etc.)
        for domain, db_col in DOMAIN_TO_DB_COLUMN.items():
            csv_col = f'_{domain}'
            rec[csv_col] = _ensure_json_string(getattr(b, db_col, None))
        records.append(rec)

    df = pd.DataFrame(records)
    logger.info(
        f"[load_buyers_as_dataframe] Loaded {len(df)} historical buyers "
        f"(data_source_id={data_source_id})"
    )
    return df
