"""
Leads & Prospects Routes
API endpoints for lead management, scoring, and generation
Fully ported from old_accurate_code/api_server.py
"""
import logging
import traceback
import os
from datetime import datetime
from typing import Optional, List, Dict, Any

from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File, Body
from sqlalchemy.orm import Session

from database import get_db
from routes.dependencies import get_data_source_header
from routes.schemas import BulkLeadUpdate, GenerateLeadsRequest, DiscoverLeadsRequest
from core.config import LEAD_SOURCE_GENERATED
from core.config import LLM_BULLET_LIST_FORMATTING
from services import lead_service

router = APIRouter(tags=["Leads & Prospects"])
logger = logging.getLogger(__name__)

OPENAI_MODEL_LEAD_REASON = os.getenv("OPENAI_MODEL_LEAD_REASON", "gpt-4.1-mini")


# ============================================================
# PROSPECTS / UNIFIED LEADS
# ============================================================

@router.get("/prospects")
def get_unified_prospects(
    category: Optional[str] = Query(None),
    limit: int = Query(100, ge=1, le=1000000),
    cursor_id: Optional[int] = Query(None),
    contacted: Optional[bool] = Query(None),
    deleted: Optional[bool] = Query(None),
    pipeline_run_id: Optional[str] = Query(None),
    lead_source: Optional[str] = Query(None, description="'uploaded' or 'Audience AI'"),
    entity_type: Optional[str] = Query(None, description="'person' or 'business'"),
    # ── Location filters (all optional, can be combined) ──────────────────
    zip: Optional[str] = Query(None, description="ZIP code e.g. '78520' or '78520-1518'"),
    cbsa: Optional[int] = Query(None, description="CBSA code e.g. 15180"),
    city: Optional[str] = Query(None, description="City name e.g. 'Brownsville'"),
    state: Optional[str] = Query(None, description="2-letter state code e.g. 'TX'"),
    county: Optional[str] = Query(None, description="County name e.g. 'Cameron'"),
    db: Session = Depends(get_db),
    data_source: str = Depends(get_data_source_header)
):
    """
    Get unified prospects from both uploaded leads and AI-generated leads.

    All leads live in the single 'leads' table, distinguished by lead_source column.
    Supports cursor-based pagination, filtering by category, contact status, etc.

    Optional location filters (all combinable):
      ?state=TX
      ?city=Brownsville
      ?county=Cameron
      ?cbsa=15180
      ?zip=78520-1518

    Returns a flat list of lead objects (same shape as old api_server.py /api/prospects).
    """
    try:
        # NOTE: FastAPI auto-decodes query parameters — no manual unquote needed.
        # Using unquote_plus() here would double-decode and corrupt literal '+' chars
        # in category names (e.g. "Sports + Education" → "Sports   Education").

        result = lead_service.get_unified_leads(
            db=db,
            category=category,
            limit=limit,
            cursor_id=cursor_id,
            data_source=data_source,
            contacted=contacted,
            deleted=deleted,
            pipeline_run_id=pipeline_run_id,
            lead_source=lead_source,
            entity_type=entity_type,
            zip_code=zip,
            cbsa=cbsa,
            city=city,
            state=state,
            county=county,
        )
        # Return flat list for backwards compatibility with old frontend
        return result.get("leads", result)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.patch("/prospects/{lead_id}")
def update_prospect(
    lead_id: str,
    is_contacted: Optional[bool] = Body(None),   # Body to match old api_server.py
    is_deleted: Optional[bool] = Body(None),
    db: Session = Depends(get_db),
    data_source: str = Depends(get_data_source_header)
):
    """
    Update a single lead's status (contacted / deleted).

    lead_id: plain integer string (e.g. "123") or legacy prefixed
             string ("prospect_123", "newlead_456") — both accepted.
    """
    try:
        result = lead_service.update_lead_status(
            db=db,
            lead_id=lead_id,
            is_contacted=is_contacted,
            is_deleted=is_deleted,
            data_source=data_source
        )
        if not result:
            raise HTTPException(status_code=404, detail=f"Lead '{lead_id}' not found")
        return {
            "status": "success",
            "id": result["id"],
            "lead_source": result["lead_source"],
            "is_contacted": result["is_contacted"],
            "is_deleted": result["is_deleted"],
            "message": "Lead updated successfully"
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.patch("/prospects")
def bulk_update_prospects(
    body: BulkLeadUpdate,
    db: Session = Depends(get_db),
    data_source: str = Depends(get_data_source_header)
):
    """
    Bulk update multiple leads' status (contacted / deleted).

    Request body:
        { "prospect_ids": ["123", "456"], "is_contacted": true }
    """
    try:
        result = lead_service.bulk_update_leads(
            db=db,
            lead_ids=body.prospect_ids,
            is_contacted=body.is_contacted,
            is_deleted=body.is_deleted,
            data_source=data_source
        )
        return {
            "status": "success",
            "updated_count": result.get("updated", 0),
            "total_requested": len(body.prospect_ids),
            "ids": body.prospect_ids
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/prospects/stats/summary")
def get_prospects_stats(
    db: Session = Depends(get_db),
    data_source: str = Depends(get_data_source_header),
    pipeline_run_id: Optional[str] = Query(None)
):
    """Get prospect / lead statistics summary including counts by category."""
    try:
        result = lead_service.get_lead_statistics(
            db=db,
            data_source=data_source,
            pipeline_run_id=pipeline_run_id
        )
        return {
            "total_prospects": result.get("total_leads", 0),
            "by_category": result.get("by_category", {}),
            "categories_count": result.get("categories_count", 0)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ============================================================
# LEADS (Audience AI audience-generated)
# ============================================================

@router.get("/leads")
def get_leads(
    category: Optional[str] = Query(None),
    limit: int = Query(100, ge=1, le=10000),
    detailed: bool = Query(False),
    # ── Location filters (all optional, can be combined) ──────────────────
    zip: Optional[str] = Query(None, description="ZIP code e.g. '78520' or '78520-1518'"),
    cbsa: Optional[int] = Query(None, description="CBSA code e.g. 15180"),
    city: Optional[str] = Query(None, description="City name e.g. 'Brownsville'"),
    state: Optional[str] = Query(None, description="2-letter state code e.g. 'TX'"),
    county: Optional[str] = Query(None, description="County name e.g. 'Cameron'"),
    db: Session = Depends(get_db),
    data_source: str = Depends(get_data_source_header)
):
    """
    Get Audience AI leads (lead_source='Audience AI') filtered by category.

    Set ?detailed=true to include full enrichment domain data.

    Optional location filters (all combinable):
      ?state=TX
      ?city=Brownsville
      ?county=Cameron
      ?cbsa=15180
      ?zip=78520-1518
    """
    try:
        from crud.data_sources import get_data_source_id_by_name
        from crud import leads as leads_crud

        data_source_id = get_data_source_id_by_name(db, data_source)
        if not data_source_id:
            raise HTTPException(status_code=404,
                                detail=f"Data source '{data_source}' not found")

        lead_list = leads_crud.get_leads(
            db=db,
            data_source_id=data_source_id,
            category=category,
            lead_source=LEAD_SOURCE_GENERATED,
            limit=limit,
            zip_code=zip,
            cbsa=cbsa,
            city=city,
            state=state,
            county=county,
        )

        if detailed:
            return [
                {
                    "id": lead.id, "person_id": lead.person_id,
                    "category": lead.category, "persona": lead.persona,
                    "name": lead.name, "email": lead.email, "phone": lead.phone,
                    "address": lead.address, "employment": lead.employment,
                    "demographic": lead.demographic, "financial": lead.financial,
                    "household": lead.household, "interest": lead.interest,
                    "lifestyle": lead.lifestyle, "political": lead.political,
                    "purchase": lead.purchase, "content": lead.content,
                    "is_contacted": lead.is_contacted, "is_deleted": lead.is_deleted,
                    "created_at": lead.created_at.isoformat() if lead.created_at else None
                }
                for lead in lead_list
            ]
        else:
            return [
                {
                    "id": lead.id, "person_id": lead.person_id,
                    "category": lead.category, "persona": lead.persona,
                    "name": lead.name, "email": lead.email, "phone": lead.phone,
                    "is_contacted": lead.is_contacted, "is_deleted": lead.is_deleted,
                    "created_at": lead.created_at.isoformat() if lead.created_at else None
                }
                for lead in lead_list
            ]

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/leads/ranked")
def get_ranked_leads(
    category: Optional[str] = Query(None),
    limit: int = Query(100, ge=1, le=10000),
    db: Session = Depends(get_db),
    data_source: str = Depends(get_data_source_header)
):
    """Get uploaded/scored leads sorted by best_segment_score descending."""
    try:
        from crud.data_sources import get_data_source_id_by_name
        from crud import leads as leads_crud

        data_source_id = get_data_source_id_by_name(db, data_source)
        if not data_source_id:
            raise HTTPException(status_code=404,
                                detail=f"Data source '{data_source}' not found")

        lead_list = leads_crud.get_leads(
            db=db,
            data_source_id=data_source_id,
            category=category,
            lead_source="uploaded",
            limit=limit
        )

        ranked = sorted(lead_list,
                        key=lambda entry: entry.best_segment_score or 0,
                        reverse=True)

        return [
            {
                "id": lead.id, "person_id": lead.person_id,
                "first_name": lead.first_name, "last_name": lead.last_name,
                "email": lead.email, "phone": lead.phone,
                "phone1": lead.phone1, "phone2": lead.phone2, "phone3": lead.phone3,
                "email1": lead.email1, "email2": lead.email2, "email3": lead.email3,
                "company_name": lead.company_name, "title": lead.title,
                "category": lead.category,
                "best_segment_score": lead.best_segment_score,
                "all_segment_scores": lead.all_segment_scores,
                "messaging_flow": lead.messaging_flow,
                "description": lead.description,
                "is_contacted": lead.is_contacted, "is_deleted": lead.is_deleted,
                "lead_source": lead.lead_source,
                "created_at": lead.created_at.isoformat() if lead.created_at else None
            }
            for lead in ranked
        ]
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/leads/generate-reason")
async def generate_lead_reason(
    lead_id: int = Body(..., embed=True),
    db: Session = Depends(get_db),
    data_source: str = Depends(get_data_source_header)
):
    """Generate an AI-powered reason / description for why a lead is a good fit."""
    try:
        from crud import leads as leads_crud
        from core.openai_client import openai_client

        lead = leads_crud.get_lead_by_id(db, lead_id)
        if not lead:
            raise HTTPException(status_code=404, detail="Lead not found")

        context = f"Category: {lead.category}\n"
        if lead.company_name:
            context += f"Company: {lead.company_name}\n"
        if lead.title:
            context += f"Title: {lead.title}\n"
        if lead.best_segment_score:
            context += f"Score: {lead.best_segment_score}\n"

        response = openai_client.chat.completions.create(
            model=OPENAI_MODEL_LEAD_REASON,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Generate a brief 2-3 sentence explanation of why this person "
                        "is a good lead for the given category. Be specific and actionable.\n\n"
                        + LLM_BULLET_LIST_FORMATTING
                    )
                },
                {"role": "user", "content": context}
            ],
            max_tokens=200,
            temperature=0,
            top_p=1,
        )
        reason = response.choices[0].message.content.strip()
        leads_crud.update_lead(db, lead_id, description=reason)
        return {"lead_id": lead_id, "reason": reason,
                "generated_at": datetime.utcnow().isoformat()}

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ============================================================
# LEAD SCORING  (Phase I — full MCP resolve + enrich pipeline)
# ============================================================

@router.post("/lead_scoring")
async def lead_scoring_endpoint(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    data_source: str = Depends(get_data_source_header)
):
    """
    Score leads from an uploaded CSV file against ICP templates.

    Full pipeline (ported from old_accurate_code/api_server.py):
    1. LLM column discovery
    2. Phone + email normalisation and deduplication
    3. MCP resolve_identities (batches of 999) → person_id mapping
    4. Person_ID deduplication
    5. MCP get_person (batches of 1000) → enriched profile per person
    6. Skip leads with empty profiles (no scoreable domains)
    7. 3-tier ICP scoring (exact → value-agnostic → prevalence fallback)
    8. Upsert enriched lead into the 'leads' table (email+data_source_id dedup)
    """
    if not file.filename.endswith('.csv'):
        raise HTTPException(status_code=400, detail="Only CSV files are supported.")

    from io import StringIO
    import json
    import uuid as _uuid
    import pandas as pd

    from crud.data_sources import get_data_source_id_by_name
    from crud import icps as icps_crud
    from core import discover_columns_with_llm, normalize_phone, call_mcp_tool, ENRICH_DOMAINS
    from database import Lead
    from sqlalchemy import update as sa_update

    # ── J-8 FIX: latin1 for real-world CRM/Excel exports ──────────────────────
    content = await file.read()
    df = pd.read_csv(StringIO(content.decode('latin1')))

    # Resolve data source → ID
    data_source_id = get_data_source_id_by_name(db, data_source)
    if not data_source_id:
        return {"status": "failed",
                "message": f"Data source '{data_source}' not found. "
                           "Create it via POST /api/admin/data-sources first."}

    # Get all ICP templates for this data source
    icp_list = icps_crud.get_all_icps(db, data_source_id)
    if not icp_list:
        return {"status": "failed",
                "message": "No ICP templates found for this data source. "
                           "Run the pipeline first."}

    scoring_run_id = str(_uuid.uuid4())

    # ── STEP 1: LLM column discovery ──────────────────────────────────────────
    cols = discover_columns_with_llm(df)

    def _get_col(key):
        val = cols.get(key)
        return val if (isinstance(val, str) and val in df.columns) else None

    email_col   = _get_col('email')
    phone_col   = _get_col('phone')
    company_col = _get_col('company')
    fn_col      = _get_col('first_name')
    ln_col      = _get_col('last_name')
    full_col    = _get_col('full_name')
    owner_col   = _get_col('owner_name')

    def build_name(row) -> str:
        """Priority: first+last > full_name > owner_name > company > blank."""
        if fn_col and ln_col:
            n = f"{str(row.get(fn_col, '')).strip()} {str(row.get(ln_col, '')).strip()}".strip()
            if n:
                return n
        if full_col:
            n = str(row.get(full_col, '')).strip()
            if n and n.lower() not in ('nan', ''):
                return n
        if owner_col:
            n = str(row.get(owner_col, '')).strip()
            if n and n.lower() not in ('nan', ''):
                # Handle "Last, First" format common in owner columns
                if ',' in n:
                    parts = [p.strip() for p in n.split(',', 1)]
                    return f"{parts[1]} {parts[0]}"
                return n
        if company_col:
            n = str(row.get(company_col, '')).strip()
            if n and n.lower() not in ('nan', ''):
                return n
        return ''

    df['std_name'] = df.apply(build_name, axis=1)

    final_df = pd.DataFrame({
        'email':    df[email_col]   if email_col   else "",
        'phone':    df[phone_col]   if phone_col   else "",
        'company':  df[company_col] if company_col else "",
        'std_name': df['std_name']
    }).fillna("")

    for col in ['email', 'phone', 'company', 'std_name']:
        final_df[col] = final_df[col].astype(str).str.strip()
    final_df['phone'] = final_df['phone'].apply(normalize_phone)

    # ── STEP 2: Deduplication before identity resolution ─────────────────────
    input_rows = len(final_df)
    if email_col:
        final_df = final_df[
            (final_df['email'] == '') |
            (~final_df['email'].duplicated(keep='first'))
        ].copy()
    if phone_col:
        final_df = final_df[
            (final_df['phone'] == '') |
            (~final_df['phone'].duplicated(keep='first'))
        ].copy()
    final_df = final_df.reset_index(drop=True)
    csv_duplicates_removed = input_rows - len(final_df)

    # ── STEP 3: MCP resolve_identities ───────────────────────────────────────
    phones = final_df[final_df['phone'] != '']['phone'].unique().tolist()
    emails = final_df[final_df['email'] != '']['email'].unique().tolist()

    phone_map: Dict[str, Any] = {}
    email_map: Dict[str, Any] = {}

    for batch in [phones[i:i + 999] for i in range(0, len(phones), 999)]:
        res = call_mcp_tool(
            "resolve_identities",
            {
                "multi_identifiers": [
                    {"id_type": "phone", "hash_type": "plaintext", "values": batch}
                ],
                "identifier_types": ["phone"]
            }
        )
        if res and isinstance(res, dict) and res.get("identities"):
            for iden in res["identities"]:
                if not isinstance(iden, dict):
                    continue
                for m in iden.get("matches", []):
                    if isinstance(m, dict) and m.get("criterion_type") == "phone_plaintext":
                        phone_map[m["criterion_value"]] = iden

    for batch in [emails[i:i + 999] for i in range(0, len(emails), 999)]:
        res = call_mcp_tool(
            "resolve_identities",
            {
                "multi_identifiers": [
                    {"id_type": "email", "hash_type": "plaintext", "values": batch}
                ],
                "identifier_types": ["email"]
            }
        )
        if res and isinstance(res, dict) and res.get("identities"):
            for iden in res["identities"]:
                if not isinstance(iden, dict):
                    continue
                for m in iden.get("matches", []):
                    if isinstance(m, dict) and m.get("criterion_type") == "email_plaintext":
                        email_map[m["criterion_value"]] = iden

    final_df["Person_ID"] = None
    for idx, row in final_df.iterrows():
        identity = phone_map.get(row['phone']) or email_map.get(row['email'])
        if identity and isinstance(identity, dict) and \
                identity.get('overall_quality_score', 0) >= 0.5:
            final_df.at[idx, "Person_ID"] = str(identity['person_id'])

    resolved_leads = final_df[final_df["Person_ID"].notna()].copy()

    # Person_ID dedup
    before_pid_dedup = len(resolved_leads)
    resolved_leads = resolved_leads.drop_duplicates(
        subset=['Person_ID'], keep='first'
    ).reset_index(drop=True)
    pid_dupes_removed = before_pid_dedup - len(resolved_leads)

    # ── STEP 4: MCP get_person enrichment ─────────────────────────────────────
    p_ids = resolved_leads['Person_ID'].unique().tolist()
    all_profiles: List[Dict] = []

    for batch in [p_ids[i:i + 1000] for i in range(0, len(p_ids), 1000)]:
        res = call_mcp_tool(
            "get_person",
            {
                "person_ids": batch,
                "domains": [
                    "lifestyle", "interest", "financial", "household",
                    "demographic", "purchase", "affinity", "intent", "phone", "email"
                ]
            }
        )
        if res and isinstance(res, dict) and res.get("profiles"):
            all_profiles.extend(res["profiles"])

    profile_map = {str(p.get('person_id')): p for p in all_profiles}

    # ── STEP 5: Score each resolved lead ──────────────────────────────────────
    processed_count = 0
    category_counts: Dict[str, int] = {}
    SCORE_DOMAINS = [
        'demographic', 'interest', 'financial', 'purchase', 'lifestyle',
        'household', 'political', 'affinity', 'intent'
    ]

    for _, lead_row in resolved_leads.iterrows():
        pid = lead_row['Person_ID']
        profile = profile_map.get(pid)
        if not profile:
            continue

        # Build enriched profile dict from get_person domains
        full_profile = profile.get('domains', {})

        phones_list = full_profile.get('phones') or []
        emails_list = full_profile.get('emails') or []

        phone1 = (phones_list[0].get('phone_number')
                  if phones_list and isinstance(phones_list[0], dict)
                  else (lead_row['phone'] if lead_row['phone'] != '' else None))
        phone2 = (phones_list[1].get('phone_number')
                  if len(phones_list) > 1 and isinstance(phones_list[1], dict) else None)
        phone3 = (phones_list[2].get('phone_number')
                  if len(phones_list) > 2 and isinstance(phones_list[2], dict) else None)
        email1 = (emails_list[0].get('email_address')
                  if emails_list and isinstance(emails_list[0], dict)
                  else (lead_row['email'] if lead_row['email'] != '' else None))
        email2 = (emails_list[1].get('email_address')
                  if len(emails_list) > 1 and isinstance(emails_list[1], dict) else None)
        email3 = (emails_list[2].get('email_address')
                  if len(emails_list) > 2 and isinstance(emails_list[2], dict) else None)

        # Annotate the profile dict for scoring
        full_profile['email']  = email1
        full_profile['phone']  = phone1
        full_profile['name']   = {'full_name': lead_row['std_name']}

        # Skip leads with no enrichable domains
        if not any(full_profile.get(d) for d in SCORE_DOMAINS):
            category_counts["skipped_empty_profile"] = \
                category_counts.get("skipped_empty_profile", 0) + 1
            continue

        scoring_res = lead_service.calculate_lead_scores(
            full_profile, icp_list, person_id=pid
        )
        best_cat = scoring_res["best_category"]

        if best_cat == "Unclassified":
            category_counts["Unclassified"] = category_counts.get("Unclassified", 0) + 1
            continue  # don't save unclassified leads

        # Get messaging / description from best-matching ICP
        best_icp = next((i for i in icp_list if i.category == best_cat), None)
        description = f"Lead matching {best_cat} segment"
        messaging_flow = {}
        if best_icp and best_icp.personas:
            description = best_icp.personas[0].get('description', description)
            messaging_flow = best_icp.personas[0].get('messaging_recommendations', {})

        lead_data = {
            "person_id": pid,
            "first_name": lead_row['std_name'].split(' ')[0],
            "last_name": ' '.join(lead_row['std_name'].split(' ')[1:])
                         if ' ' in lead_row['std_name'] else '',
            "company_name": lead_row['company'],
            "email": email1,
            "phone": phone1,
            "phone1": phone1, "phone2": phone2, "phone3": phone3,
            "email1": email1, "email2": email2, "email3": email3,
            "category": best_cat,
            "best_segment_score": scoring_res["best_score"],
            "all_segment_scores": scoring_res["all_scores"],
            "messaging_flow": (json.dumps(messaging_flow)
                               if isinstance(messaging_flow, dict)
                               else str(messaging_flow)),
            "description": description,
            "lead_source": "uploaded",
            "data_source_id": data_source_id,
            "pipeline_run_id": scoring_run_id,
        }

        # Upsert: email + data_source_id + pipeline_run_id dedup
        email_val = (lead_data.get('email') or '').strip()
        if email_val:
            result = db.execute(
                sa_update(Lead)
                .where(
                    Lead.email == email_val,
                    Lead.data_source_id == data_source_id,
                    Lead.pipeline_run_id == scoring_run_id,
                    Lead.lead_source == 'uploaded',
                )
                .values(**lead_data)
                .execution_options(synchronize_session="fetch")
            )
            if result.rowcount > 0:
                category_counts[best_cat] = category_counts.get(best_cat, 0) + 1
                processed_count += 1
                continue

        db.add(Lead(**lead_data))
        category_counts[best_cat] = category_counts.get(best_cat, 0) + 1
        processed_count += 1

    try:
        db.commit()
    except Exception as commit_err:
        db.rollback()
        return {"status": "failed", "message": f"DB commit error: {str(commit_err)}"}

    summary_parts = [
        f"{count} leads for '{cat}'"
        for cat, count in category_counts.items()
        if cat not in ("Unclassified", "skipped_empty_profile")
    ]
    return {
        "status": "completed",
        "message": f"Lead scoring completed: {'; '.join(summary_parts) or 'no leads scored'}",
        "count": processed_count,
        "details": category_counts,
        "deduplication": {
            "input_rows": input_rows,
            "csv_duplicates_removed": csv_duplicates_removed,
            "after_csv_dedup": input_rows - csv_duplicates_removed,
            "person_id_duplicates_removed": pid_dupes_removed,
            "rows_scored": len(resolved_leads),
        }
    }


# ============================================================
# NEW LEADS (Audience AI audience generation)
# ============================================================

@router.post("/new_leads")
async def generate_new_leads(
    body: GenerateLeadsRequest,
    strategy: str = Query(
        "reach",
        pattern="^(reach|balanced|precision)$",
        description="Expression strategy: reach (default) | balanced | precision",
    ),
    db: Session = Depends(get_db),
    data_source: str = Depends(get_data_source_header),
):
    """
    Generate new leads for a persona using MCP audience generation.

    MCP workflow:
        1. Load ICP + locate target persona
        2. generate_audience (pipeline ICPs) OR entity_find_by_expression (AI ICPs)
        3. Download audience CSV
        4. Dedup against existing leads
        5. Batch enrich (get_person / entity_enrich)
        6. Score & insert

    Query params:
        ?strategy=reach|balanced|precision   (default "reach")
    """
    try:
        result = lead_service.generate_leads_for_persona(
            db=db,
            category=body.category,
            persona_name=body.persona_name,
            data_source=data_source,
            count=body.limit or 100,
            pipeline_run_id=None,
            strategy=strategy,
        )

        if "error" in result:
            logger.error("[/new_leads] service returned error: %s", result["error"])
            raise HTTPException(status_code=400, detail=result["error"])

        return result

    except HTTPException:
        raise
    except Exception as e:
        logger.error(
            "[/new_leads] unhandled exception category=%r persona=%r strategy=%s:\n%s",
            body.category, body.persona_name, strategy, traceback.format_exc(),
        )
        raise HTTPException(status_code=500, detail=str(e))



# ============================================================
# LEAD DISCOVERY (Natural Language → trait_search → entity_find → entity_enrich)
# ============================================================

@router.post("/discover_leads")
async def discover_leads(
    body: DiscoverLeadsRequest,
    db: Session = Depends(get_db),
    data_source: str = Depends(get_data_source_header)
):
    """
    Discover new leads using a natural language query.

    Pipeline:
        1. trait_search — semantic search for traits matching the query
        2. Build OR expression from the top N trait hashes
        3. entity_find — find audience matching the expression (+ optional geo filter)
        4. entity_enrich — enrich each lead with demographic/financial/etc. data
        5. Save enriched leads to the database

    Request body:
        {
            "query": "people interested in soccer and live events",
            "category": "Soccer Fans",
            "limit": 100,
            "top_n_traits": 10,
            "domains": ["interest", "affinity"]   // optional
        }

    Headers:
        Data-Source: <data_source_name>   (required)

    Returns:
        Generated lead count, traits used, total audience matched
    """
    try:
        result = lead_service.discover_leads_from_query(
            db=db,
            query=body.query,
            category=body.category,
            data_source=data_source,
            limit=body.limit,
            top_n_traits=body.top_n_traits,
            domains=body.domains,
        )

        if "error" in result:
            raise HTTPException(status_code=400, detail=result["error"])

        return result

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
