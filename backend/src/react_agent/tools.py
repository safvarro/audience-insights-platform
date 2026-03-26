"""Tools for the Audience AI Agent — capabilities on new DB schema (Buyer, Lead, DataSource)."""
import hashlib
import json as _json_top
import logging
import os
import re
import csv
import copy
from difflib import SequenceMatcher
from typing import Any, Callable, Dict, List, Optional, Annotated, Tuple
from datetime import datetime

import requests
from langchain_core.tools import tool, InjectedToolArg
from langchain_core.runnables import RunnableConfig

# Add project root to path to import database functions
import sys
from pathlib import Path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

# Import from NEW database schema
from database import SessionLocal, Buyer, ICPTemplate, Lead, DataSource
from sqlalchemy import or_, and_, func
from sqlalchemy.orm.attributes import flag_modified

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
# Auto-export to CSV when result count exceeds this threshold.
# Any tool that accepts export_csv=True will ALSO auto-trigger if count > threshold.
CSV_AUTO_EXPORT_THRESHOLD = 15

logger = logging.getLogger(__name__)


def _user_safe_tool_message(context: str) -> str:
    """Return text for the LLM when a tool hits an exception (no internal details)."""
    return (
        f"I could not complete the {context} just now. "
        "Please try different parameters, a narrower request, or ask in another way — I can still help."
    )


def get_db_session():
    """Get a database session."""
    return SessionLocal()


def get_data_source_id(session, data_source_name: str) -> Optional[int]:
    """
    Resolve a data source name string to its integer ID in the new schema.
    Uses case-insensitive partial match so 'zoom-info' and 'Zoom-Info' both work.

    Args:
        session: SQLAlchemy session
        data_source_name: Name like 'zoom-info', 'indy-11'

    Returns:
        DataSource.id (int) or None if not found
    """
    if not data_source_name:
        return None
    ds = session.query(DataSource).filter(
        DataSource.name.ilike(f"%{data_source_name}%")
    ).first()
    return ds.id if ds else None


def export_to_csv(
    data: List[dict],
    filename_prefix: str,
    config: Optional[RunnableConfig] = None
) -> str:
    """Export data to CSV file in /tmp/exports directory.

    Args:
        data: List of dictionaries to export
        filename_prefix: Prefix for the filename (e.g., 'leads', 'customers')
        config: Runtime configuration with base_url for full URL generation

    Returns:
        Full download URL for the exported file, or None if data is empty.
    """
    if not data:
        return None

    # Create exports directory if it doesn't exist
    export_dir = Path("/tmp/exports")
    export_dir.mkdir(parents=True, exist_ok=True)

    # Generate timestamped filename
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"{filename_prefix}_{timestamp}.csv"
    filepath = export_dir / filename

    # Write CSV
    with open(filepath, 'w', newline='', encoding='utf-8') as f:
        if data:
            writer = csv.DictWriter(f, fieldnames=data[0].keys())
            writer.writeheader()
            writer.writerows(data)

    # Get base URL from config (automatically detected from request)
    base_url = "http://localhost:8000"  # Default fallback
    if config:
        base_url = config.get("configurable", {}).get("base_url", base_url)

    # Return full download URL
    return f"{base_url}/api/download-export/{filename}"


# ---------------------------------------------------------------------------
# Sports interest keys for the virtual "sports" section in get_enriched_insights
# ---------------------------------------------------------------------------
_SPORTS_INTEREST_KEYS = {
    "Ball Sports": ["Football", "Basketball", "Baseball", "Hockey", "Soccer", "Tennis", "Golf"],
    "Motor Sports": ["Cars", "Nascar", "Motor Racing"],
    "Outdoor Sports": ["Fishing", "Hunting", "Camping Hiking", "Outdoors Hunting", "Snow Skiing", "Boating Sailing", "Outdoors"],
    "Fitness / Active": ["Fitness", "Aerobics", "Walking"],
    "Collecting / Fan": ["Sports Memorabilia Collector"],
}

# ---------------------------------------------------------------------------
# Divider helpers for response formatting
# ---------------------------------------------------------------------------
_DIV = "━" * 40


def _md_cell(val: Any, max_len: int = 96) -> str:
    """Escape/sanitize text for a single GFM markdown table cell."""
    s = str(val if val is not None else "")
    s = s.replace("|", "·").replace("\n", " ")
    s = " ".join(s.split())
    if len(s) > max_len:
        s = s[: max_len - 1] + "…"
    return s if s else "—"


def _gfm_row(*cells: str) -> str:
    """One GFM table row with spaced pipes (matches prompts.py canonical layout)."""
    return "| " + " | ".join(cells) + " |"


def _gfm_sep_left(num_cols: int) -> str:
    """Separator row; :--- per column for left-aligned cells."""
    return "| " + " | ".join([":---"] * num_cols) + " |"


def _format_leads_preview_tables(preview_results: List[dict]) -> str:
    """Build GitHub-flavored Markdown tables for chat UIs that render Markdown (e.g. marked.js)."""
    uploaded = [x for x in preview_results if x.get("source") == "uploaded"]
    ai_rows = [x for x in preview_results if x.get("source") == "Audience AI"]
    chunks: List[str] = []
    both_kinds = bool(uploaded and ai_rows)

    if uploaded:
        title = "**Uploaded leads**\n\n" if both_kinds else "**Leads**\n\n"
        hdr = _gfm_row(
            "#",
            "Name",
            "Company",
            "Email",
            "Phone",
            "Category",
            "Score",
            "Contacted",
        )
        sep = _gfm_sep_left(9)
        lines = [hdr, sep]
        for i, lead in enumerate(uploaded, 1):
            em = ", ".join(lead["emails"])
            ph = ", ".join(lead["phones"])
            lines.append(
                _gfm_row(
                    str(i),
                    _md_cell(lead["name"], 36),
                    _md_cell(lead["company"], 28),
                    _md_cell(em, 44),
                    _md_cell(ph, 24),
                    _md_cell(lead["category"], 22),
                    _md_cell(lead["score"], 10),
                    _md_cell(lead["contacted"], 10),
                )
            )
        chunks.append(title + "\n".join(lines))

    if ai_rows:
        title = "**Audience AI leads**\n\n" if both_kinds else "**Leads**\n\n"
        hdr = _gfm_row(
            "#",
            "Name",
            "Person ID",
            "Email",
            "Phone",
            "Category",
            "Persona",
            "Contacted",
        )
        sep = _gfm_sep_left(9)
        lines = [hdr, sep]
        for i, lead in enumerate(ai_rows, 1):
            em = ", ".join(lead["emails"])
            ph = ", ".join(lead["phones"])
            lines.append(
                _gfm_row(
                    str(i),
                    _md_cell(lead["name"], 32),
                    _md_cell(lead.get("person_id"), 28),
                    _md_cell(em, 44),
                    _md_cell(ph, 24),
                    _md_cell(lead["category"], 20),
                    _md_cell(lead["persona"], 28),
                    _md_cell(lead["contacted"], 10),
                )
            )
        chunks.append(title + "\n".join(lines))

    return "\n\n".join(chunks)


def _fetch_audience_lead_dicts(
    session,
    *,
    ds_id: Optional[int],
    category: str,
    persona_substring: str,
    limit: int,
) -> List[dict]:
    """Recent Audience AI leads for markdown preview (matches get_leads column semantics)."""
    q = session.query(Lead).filter(
        Lead.lead_source == "Audience AI",
        Lead.is_deleted == False,  # noqa: E712
    )
    if ds_id:
        q = q.filter(Lead.data_source_id == ds_id)
    if category:
        q = q.filter(Lead.category.ilike(f"%{category.strip()}%"))
    if persona_substring:
        q = q.filter(Lead.persona.ilike(f"%{persona_substring.strip()}%"))
    q = q.order_by(Lead.created_at.desc()).limit(max(1, min(limit, 100)))

    out: List[dict] = []
    for nl in q.all():
        first_name = nl.first_name or ""
        last_name = nl.last_name or ""
        if not first_name and nl.name and isinstance(nl.name, dict):
            first_name = nl.name.get("first_name", "")
            last_name = nl.name.get("last_name", "") or ""
        display_name = f"{first_name} {last_name}".strip() or "N/A"
        emails = [e for e in [nl.email or nl.email1, nl.email2, nl.email3] if e]
        phones = [ph for ph in [nl.phone or nl.phone1, nl.phone2, nl.phone3] if ph]
        out.append({
            "source": "Audience AI",
            "person_id": nl.person_id,
            "name": display_name,
            "emails": emails if emails else ["N/A"],
            "phones": phones if phones else ["N/A"],
            "category": nl.category,
            "persona": nl.persona or "N/A",
            "contacted": "Yes" if nl.is_contacted else "No",
        })
    return out


def _format_audience_ai_preview_markdown(preview_results: List[dict]) -> str:
    """GFM pipe table for Audience AI leads (same shape as chat UI expectations)."""
    if not preview_results:
        return ""
    hdr = _gfm_row(
        "#",
        "Name",
        "Person ID",
        "Email",
        "Phone",
        "Category",
        "Persona",
        "Contacted",
    )
    sep = _gfm_sep_left(9)
    lines = [hdr, sep]
    for i, lead in enumerate(preview_results, 1):
        em = ", ".join(lead["emails"])
        ph = ", ".join(lead["phones"])
        lines.append(
            _gfm_row(
                str(i),
                _md_cell(lead["name"], 36),
                _md_cell(lead.get("person_id"), 28),
                _md_cell(em, 56),
                _md_cell(ph, 36),
                _md_cell(lead["category"], 22),
                _md_cell(lead["persona"], 36),
                _md_cell(lead["contacted"], 10),
            )
        )
    return "**Leads**\n\n" + "\n".join(lines)


def _label_similarity(user_label: str, persona_name: str) -> float:
    """Score 0–1 for matching a free-text audience phrase to a stored persona name."""
    a = (user_label or "").strip().lower()
    b = (persona_name or "").strip().lower()
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    if a in b or b in a:
        return 0.94
    return SequenceMatcher(None, a, b).ratio()


def _resolve_audience_label_to_persona(
    session,
    data_source_id: Optional[int],
    audience_label: str,
    category_hint: Optional[str],
    min_score: float = 0.46,
) -> Tuple[Optional[str], Optional[str], Optional[str]]:
    """
    Match ``audience_label`` to a persona already stored on an ICPTemplate.

    Returns:
        (category, persona_name, error_message) — error_message set if no confident match.
    """
    hint = (category_hint or "").strip()
    q = session.query(ICPTemplate)
    if data_source_id:
        q = q.filter(ICPTemplate.data_source_id == data_source_id)
    if hint:
        q = q.filter(ICPTemplate.category.ilike(f"%{hint}%"))

    rows = q.all()
    if not rows:
        suf = f" for segment '{hint}'" if hint else ""
        return None, None, f"No stored audience (ICP) found{suf}."

    best_cat: Optional[str] = None
    best_persona: Optional[str] = None
    best_score = 0.0

    for icp in rows:
        cat = icp.category or ""
        for p in icp.personas or []:
            if not isinstance(p, dict):
                continue
            pname = (p.get("name") or "").strip()
            if not pname:
                continue
            sc = _label_similarity(audience_label, pname)
            if sc > best_score:
                best_score = sc
                best_cat = cat
                best_persona = pname

    if best_score < min_score or not best_cat or not best_persona:
        samples: List[str] = []
        for icp in rows[:12]:
            for p in icp.personas or []:
                if isinstance(p, dict) and p.get("name"):
                    samples.append(f"{icp.category}: {p['name']}")
        tail = ""
        if samples:
            preview = "; ".join(samples[:20])
            tail = f" Examples in your data: {preview}"
        return None, None, (
            f'Could not match "{audience_label}" to a stored persona name.{tail}'
        )

    logger.info(
        "generate_audience_leads: resolved label=%r -> category=%r persona=%r score=%.2f",
        audience_label,
        best_cat,
        best_persona,
        best_score,
    )
    return best_cat, best_persona, None


def _resolve_persona_name_only(
    session,
    data_source_id: Optional[int],
    persona_query: str,
    min_score: float = 0.56,
) -> Tuple[Optional[str], Optional[str], Optional[str]]:
    """Resolve a persona label without category to (category, persona_name)."""
    pq = (persona_query or "").strip()
    if not pq:
        return None, None, "Provide a persona name."

    q = session.query(ICPTemplate)
    if data_source_id:
        q = q.filter(ICPTemplate.data_source_id == data_source_id)

    rows = q.all()
    if not rows:
        return None, None, "No stored audience (ICP) found for this workspace."

    best_cat: Optional[str] = None
    best_persona: Optional[str] = None
    best_score = 0.0

    for icp in rows:
        cat = icp.category or ""
        for p in icp.personas or []:
            if not isinstance(p, dict):
                continue
            pname = (p.get("name") or "").strip()
            if not pname:
                continue
            sc = _label_similarity(pq, pname)
            if sc > best_score:
                best_score = sc
                best_cat = cat
                best_persona = pname

    if best_score < min_score or not best_cat or not best_persona:
        return (
            None,
            None,
            f'Could not match "{pq}" to a stored persona name for this workspace.',
        )

    return best_cat, best_persona, None


# ---------------------------------------------------------------------------
# Persona / ICP edit helpers
# ---------------------------------------------------------------------------
def _normalize_icp_category_label(category: str) -> str:
    """Match get_icp_info / get_enriched_insights category normalization."""
    category = category.strip().title()
    if category.endswith("s"):
        category = category[:-1]
    return category


def _normalize_persona_name(name: str) -> str:
    return " ".join(name.strip().lower().split())


def _find_persona_index(personas: List[dict], persona_name: str) -> Optional[int]:
    target = _normalize_persona_name(persona_name)
    for i, p in enumerate(personas):
        if not isinstance(p, dict):
            continue
        pname = p.get("name")
        if isinstance(pname, str) and _normalize_persona_name(pname) == target:
            return i
    return None


def _as_personas_list(personas: Any) -> Optional[List[dict]]:
    if not isinstance(personas, list):
        return None
    out: List[dict] = []
    for item in personas:
        if isinstance(item, dict):
            out.append(item)
    return out


def _ordered_cluster_hashes_from_key_traits(key_traits: Any) -> List[str]:
    """
    Return unique cluster_hash values ordered by lift desc (missing lift treated as -inf).

    Only includes traits that look like dicts and have a non-empty cluster_hash string.
    """
    if not isinstance(key_traits, list):
        return []

    scored: List[tuple[float, str]] = []
    seen: set[str] = set()
    for t in key_traits:
        if not isinstance(t, dict):
            continue
        h = t.get("cluster_hash")
        if not isinstance(h, str) or not h.strip():
            continue
        h = h.strip()
        if h in seen:
            continue
        lift = t.get("lift")
        try:
            lift_f = float(lift) if lift is not None else float("-inf")
        except (TypeError, ValueError):
            lift_f = float("-inf")
        scored.append((lift_f, h))
        seen.add(h)

    scored.sort(key=lambda x: x[0], reverse=True)
    ordered: List[str] = []
    seen_out: set[str] = set()
    for _, h in scored:
        if h in seen_out:
            continue
        ordered.append(h)
        seen_out.add(h)
    return ordered


def _rebuild_expressions_or(
    key_traits: Any,
    *,
    reach_n: int = 2,
    balanced_n: int = 3,
    precision_n: int = 4,
) -> dict:
    hashes = _ordered_cluster_hashes_from_key_traits(key_traits)

    def join_first(n: int) -> str:
        if not hashes:
            return ""
        return " OR ".join(hashes[: max(0, n)])

    return {
        "reach": join_first(reach_n),
        "balanced": join_first(balanced_n),
        "precision": join_first(precision_n),
    }


def _get_icp_template_for_category_edit(
    session,
    *,
    category: str,
    data_source: Optional[str],
    pipeline_run_id: Optional[str],
) -> Optional[ICPTemplate]:
    """
    Fetch the ICPTemplate row to edit.

    - category matching mirrors get_icp_info (ilike partial match)
    - pipeline_run_id defaults to latest run for the resolved data source
    """
    ds_id = get_data_source_id(session, data_source) if data_source else None
    if not ds_id:
        # Without a data source scope, category partial matches could pick the wrong org/source.
        return None

    base_filters = (
        ICPTemplate.data_source_id == ds_id,
        ICPTemplate.category.ilike(f"%{category}%"),
    )

    if pipeline_run_id:
        return (
            session.query(ICPTemplate)
            .filter(*base_filters, ICPTemplate.pipeline_run_id == pipeline_run_id)
            .order_by(ICPTemplate.created_at.desc())
            .first()
        )

    # Default: latest pipeline run for this category within the data source.
    latest_run_id = (
        session.query(ICPTemplate.pipeline_run_id)
        .filter(*base_filters)
        .order_by(ICPTemplate.created_at.desc())
        .limit(1)
        .scalar()
    )
    if not latest_run_id:
        return None

    return (
        session.query(ICPTemplate)
        .filter(*base_filters, ICPTemplate.pipeline_run_id == latest_run_id)
        .order_by(ICPTemplate.created_at.desc())
        .first()
    )


# ---------------------------------------------------------------------------
# @tool get_contact_info
# ---------------------------------------------------------------------------
@tool
def get_contact_info(
    name: Optional[str] = None,
    company: Optional[str] = None,
    email: Optional[str] = None,
    phone: Optional[str] = None,
    config: Annotated[RunnableConfig, InjectedToolArg] = None,
) -> str:
    """Get contact information for a person by name, company, email address, or phone number.

    Searches BOTH the Buyer table (purchase history / ZoomInfo data) AND the Lead table
    (scored uploaded leads + Audience AI generated leads). Each result is clearly labeled
    with its source table and includes all available fields for that table.

    Args:
        name: Partial first or last name (e.g., "Alex", "John Smith")
        company: Company name or partial company name (e.g., "Microsoft")
        email: Email address to search — searches both raw and resolved email
        phone: Phone number in any format (e.g., "407-340-3361", "(407) 340-3361", "+14073403361")
               — automatically normalized, matches mobile and direct phone

    Returns:
        Contact details from Buyer and/or Lead tables, labeled with source.
        Each section header clearly states which table the record came from.
    """
    if not name and not company and not email and not phone:
        return "Please provide a name, company, email, or phone number to search."

    data_source = config.get("configurable", {}).get("data_source", "zoom-info") if config else "zoom-info"

    session = get_db_session()
    try:
        ds_id = get_data_source_id(session, data_source) if data_source else None

        # ── Helper: normalize phone to last-10-digits for suffix matching ──────
        def phone_suffix(raw: str) -> str:
            digits = re.sub(r'\D', '', raw)
            return digits[-10:] if len(digits) >= 10 else digits

        # ── 1. Query Buyer table ──────────────────────────────────────────────
        buyer_results = []
        buyer_query = session.query(Buyer)
        buyer_filters = []

        if name:
            name_parts = name.strip().split()
            for part in name_parts:
                buyer_filters.append(or_(
                    Buyer.first_name.ilike(f"%{part}%"),
                    Buyer.last_name.ilike(f"%{part}%")
                ))

        if company:
            buyer_filters.append(Buyer.company_name.ilike(f"%{company}%"))

        if email:
            email_clean = email.strip().lower()
            buyer_filters.append(or_(
                Buyer.email_address.ilike(email_clean),
                Buyer.resolved_email.ilike(email_clean)
            ))

        if phone:
            last10 = phone_suffix(phone)
            mobile_digits = func.regexp_replace(Buyer.mobile_phone, r'\D', '', 'g')
            direct_digits = func.regexp_replace(Buyer.direct_phone, r'\D', '', 'g')
            buyer_filters.append(or_(
                mobile_digits.endswith(last10),
                direct_digits.endswith(last10),
            ))

        if ds_id:
            buyer_filters.append(Buyer.data_source_id == ds_id)

        if buyer_filters:
            buyer_query = buyer_query.filter(and_(*buyer_filters))

        buyer_results = buyer_query.limit(20).all()

        # ── 2. Query Lead table ───────────────────────────────────────────────
        lead_results = []
        lead_query = session.query(Lead).filter(Lead.is_deleted == False)  # noqa: E712
        lead_filters = []

        if name:
            name_parts = name.strip().split()
            for part in name_parts:
                lead_filters.append(or_(
                    Lead.first_name.ilike(f"%{part}%"),
                    Lead.last_name.ilike(f"%{part}%")
                ))

        if company:
            lead_filters.append(Lead.company_name.ilike(f"%{company}%"))

        if email:
            email_clean = email.strip().lower()
            lead_filters.append(or_(
                Lead.email.ilike(email_clean),
                Lead.email1.ilike(email_clean),
                Lead.email2.ilike(email_clean),
                Lead.email3.ilike(email_clean),
            ))

        if phone:
            last10 = phone_suffix(phone)
            phone_digits  = func.regexp_replace(Lead.phone,  r'\D', '', 'g')
            phone1_digits = func.regexp_replace(Lead.phone1, r'\D', '', 'g')
            lead_filters.append(or_(
                phone_digits.endswith(last10),
                phone1_digits.endswith(last10),
            ))

        if ds_id:
            lead_filters.append(Lead.data_source_id == ds_id)

        if lead_filters:
            lead_query = lead_query.filter(and_(*lead_filters))

        lead_results = lead_query.limit(20).all()

        # ── 3. Build response ─────────────────────────────────────────────────
        if not buyer_results and not lead_results:
            return (
                f"No contacts found matching '{name or ''}'"
                f"{(' at ' + company) if company else ''}"
                f" in either the Buyer or Lead tables."
            )

        response_sections = []

        # ── Format Buyer results ──────────────────────────────────────────────
        def fmt_buyer(person: Buyer, idx: Optional[int] = None) -> str:
            prefix = f"{idx}. " if idx is not None else ""
            emails = []
            if person.email_address:
                emails.append(person.email_address)
            if person.resolved_email and person.resolved_email != person.email_address:
                emails.append(f"{person.resolved_email} (resolved)")
            phones = []
            if person.direct_phone:
                phones.append(f"{person.direct_phone} (direct)")
            if person.mobile_phone:
                phones.append(f"{person.mobile_phone} (mobile)")

            lines = [
                f"{prefix}*{person.first_name} {person.last_name}*  ← 📦 Buyer Record",
                f"  Person ID: {person.person_id or 'N/A'}",
                f"  Company: {person.company_name or 'N/A'}",
                f"  Title: {person.job_title or 'N/A'}",
                f"  Email: {', '.join(emails) or 'N/A'}",
                f"  Phone: {', '.join(phones) or 'N/A'}",
                f"  Address: {person.person_street or 'N/A'}",
                f"  Website: {person.website or 'N/A'}",
                f"  LinkedIn (Contact): {person.linkedin_contact_url or 'N/A'}",
                f"  LinkedIn (Company): {person.linkedin_company_url or 'N/A'}",
                f"  Employees: {person.employees or 'N/A'}",
                f"  SIC Codes: {person.sic_codes or 'N/A'}",
                f"  Revenue: ${person.revenue:,}" if person.revenue else "  Revenue: N/A",
                f"  Date Purchased: {person.date_purchased.strftime('%Y-%m-%d') if person.date_purchased else 'N/A'}",
                f"  Category: {person.category or 'N/A'}",
                f"  Resolved: {'Yes' if person.is_resolved else 'No'}"
                + (f" (score: {person.quality_score})" if person.quality_score else ""),
                f"  Resolution Source: {person.resolution_source or 'N/A'}",
            ]
            return "\n".join(lines)

        # ── Format Lead results ───────────────────────────────────────────────
        def fmt_lead(lead: Lead, idx: Optional[int] = None) -> str:
            prefix = f"{idx}. " if idx is not None else ""
            first = lead.first_name or ""
            last  = lead.last_name or ""
            # Fallback to name JSONB
            if not first and isinstance(lead.name, dict):
                first = lead.name.get("first_name", "")
                last  = lead.name.get("last_name", "") or ""
            display_name = f"{first} {last}".strip() or "N/A"

            all_emails = [e for e in [lead.email, lead.email1, lead.email2, lead.email3] if e]
            all_phones = [p for p in [lead.phone, lead.phone1, lead.phone2, lead.phone3] if p]
            # Deduplicate while preserving order
            seen_e, seen_p = set(), set()
            unique_emails = [e for e in all_emails if not (e in seen_e or seen_e.add(e))]
            unique_phones = [p for p in all_phones if not (p in seen_p or seen_p.add(p))]

            score_str = f"{lead.best_segment_score:.1f}%" if lead.best_segment_score else "N/A"
            source_label = lead.lead_source or "N/A"

            lines = [
                f"{prefix}*{display_name}*  ← 🎯 Lead Record ({source_label})",
                f"  Person ID: {lead.person_id or 'N/A'}",
                f"  Company: {lead.company_name or 'N/A'}",
                f"  Title: {lead.title or 'N/A'}",
                f"  Email(s): {', '.join(unique_emails) or 'N/A'}",
                f"  Phone(s): {', '.join(unique_phones) or 'N/A'}",
                f"  Category: {lead.category or 'N/A'}",
                f"  Persona: {lead.persona or 'N/A'}",
                f"  Best Score: {score_str}",
                f"  Lead Source: {source_label}",
                f"  Contacted: {'Yes' if lead.is_contacted else 'No'}",
            ]
            return "\n".join(lines)

        # ── Assemble output ───────────────────────────────────────────────────
        total = len(buyer_results) + len(lead_results)

        if total == 1:
            if buyer_results:
                return fmt_buyer(buyer_results[0])
            return fmt_lead(lead_results[0])

        # Multiple results
        header = f"Found *{total} result(s)* across Buyer and Lead tables:\n"
        response_sections.append(header)

        if buyer_results:
            response_sections.append(f"{_DIV}\n📦 *BUYER TABLE* ({len(buyer_results)} record(s))\n{_DIV}")
            for i, b in enumerate(buyer_results, 1):
                response_sections.append(fmt_buyer(b, i))

        if lead_results:
            response_sections.append(f"\n{_DIV}\n🎯 *LEAD TABLE* ({len(lead_results)} record(s))\n{_DIV}")
            for i, l in enumerate(lead_results, 1):
                response_sections.append(fmt_lead(l, i))

        if total >= 20:
            response_sections.append(
                "\nShowing up to 20 results per table. Narrow your search for more specific results."
            )

        return "\n\n".join(response_sections)

    except Exception:
        logger.exception("get_contact_info")
        return _user_safe_tool_message("contact search")
    finally:
        session.close()


# ---------------------------------------------------------------------------
# @tool search_customers_by_category
# ---------------------------------------------------------------------------
@tool
def search_customers_by_category(
    categories: List[str],
    filter_mode: str = "any",
    limit: Optional[int] = None,
    export_csv: bool = False,
    config: Annotated[RunnableConfig, InjectedToolArg] = None
) -> str:
    """Get customers by ICP category. Supports single or multiple categories with AND/OR logic.
    Useful when user asks customers from one category that are likely to upgrade to another category.
    Always list available categories before calling this tool.

    IMPORTANT: Always pass ALL relevant categories as a list. For upsell/upgrade questions,
    include both the source category AND the target category (e.g., ["SINGLE GAME", "SEASON"]).

    Args:
        categories: List of one or more ICP category names (e.g., ["SEASON"] or ["SINGLE GAME", "SEASON"])
        filter_mode: "any" (OR - in either category) or "all" (AND - in all categories). Default: "any"
        limit: Maximum results in preview. Use None for ALL results with CSV export.
        export_csv: Set True to always generate a CSV download link, regardless of result count.
                    CSV is also auto-generated when result count exceeds {CSV_AUTO_EXPORT_THRESHOLD}.

    Returns:
        List of customers in category/categories with contact details.
        Always return both preview results and downloadable csv if present in response.
    """
    # Determine if we should fetch all results
    fetch_all = (limit is None or limit == 0)
    preview_limit = 20 if fetch_all else (limit if limit else 20)

    data_source = config.get("configurable", {}).get("data_source", "zoom-info") if config else "zoom-info"

    # Normalize categories (handle both list input and legacy comma-separated string)
    if isinstance(categories, str):
        categories = [cat.strip() for cat in categories.split(",")]
    else:
        categories = [cat.strip() for cat in categories]

    session = get_db_session()
    try:
        # Resolve data_source → FK id
        ds_id = get_data_source_id(session, data_source) if data_source else None

        if filter_mode == "all" and len(categories) > 1:
            # AND logic — find person_ids that appear in ALL requested categories
            person_id_subq = (
                session.query(Buyer.person_id)
                .filter(
                    Buyer.person_id.isnot(None),
                    or_(*[Buyer.category.ilike(f"%{cat}%") for cat in categories])
                )
            )
            if ds_id:
                person_id_subq = person_id_subq.filter(Buyer.data_source_id == ds_id)
            person_id_subq = (
                person_id_subq
                .group_by(Buyer.person_id)
                .having(func.count(func.distinct(Buyer.category)) >= len(categories))
                .subquery()
            )

            category_filters = [Buyer.category.ilike(f"%{cat}%") for cat in categories]
            results_query = (
                session.query(Buyer)
                .filter(
                    Buyer.person_id.in_(person_id_subq),
                    or_(*category_filters)
                )
            )
            if ds_id:
                results_query = results_query.filter(Buyer.data_source_id == ds_id)
            results = results_query.all()

            if not results:
                return f"No customers found with ALL categories: {', '.join(categories)}"
        else:
            # OR logic (default) — find customers in ANY of the categories
            category_filters = [Buyer.category.ilike(f"%{cat}%") for cat in categories]
            query = session.query(Buyer).filter(or_(*category_filters))
            if ds_id:
                query = query.filter(Buyer.data_source_id == ds_id)
            results = query.all()

        if not results:
            source_suffix = f" for '{data_source}'" if data_source else ""
            return (
                f"No customers found in categories '{', '.join(categories)}'{source_suffix}. "
                f"Try `list_available_categories` to see available segments."
            )

        total_count = len(results)

        # Deduplicate by email for preview
        seen_emails = set()
        unique_results = []
        for person in results:
            email_key = (person.email_address or person.resolved_email or "").strip().lower()
            if email_key and email_key in seen_emails:
                continue
            if email_key:
                seen_emails.add(email_key)
            unique_results.append(person)
        unique_count = len(unique_results)

        # Decide whether to generate CSV
        should_export = export_csv or total_count > CSV_AUTO_EXPORT_THRESHOLD or fetch_all

        if should_export:
            csv_data = []
            for person in results:
                csv_data.append({
                    "person_id": person.person_id or "N/A",
                    "first_name": person.first_name or "N/A",
                    "last_name": person.last_name or "N/A",
                    "email": person.email_address or "N/A",
                    "resolved_email": person.resolved_email or "N/A",
                    "mobile_phone": person.mobile_phone or "N/A",
                    "direct_phone": person.direct_phone or "N/A",
                    "company": person.company_name or "N/A",
                    "job_title": person.job_title or "N/A",
                    "person_street": person.person_street or "N/A",
                    "website": person.website or "N/A",
                    "linkedin_contact_url": person.linkedin_contact_url or "N/A",
                    "linkedin_company_url": person.linkedin_company_url or "N/A",
                    "employees": person.employees or "N/A",
                    "sic_codes": person.sic_codes or "N/A",
                    "category": person.category,
                    "revenue": person.revenue or "N/A",
                    "date_purchased": person.date_purchased.strftime('%Y-%m-%d') if person.date_purchased else "N/A",
                    "is_resolved": "Yes" if person.is_resolved else "No",
                    "quality_score": person.quality_score or "N/A",
                    "resolution_source": person.resolution_source or "N/A",
                })

            csv_url = export_to_csv(csv_data, "customers", config)
            preview_results = unique_results[:preview_limit]

            if len(categories) > 1:
                mode_desc = "ALL" if filter_mode == "all" else "ANY"
                response = [f"Found *{total_count} records* ({unique_count} unique contacts) with {mode_desc} of categories: {', '.join(categories)}.\n"]
            else:
                actual_category = results[0].category if results else categories[0]
                response = [f"Found *{total_count} records* ({unique_count} unique contacts) in {actual_category} category.\n"]

            response.append(f"*Download full results:* {csv_url}\n")
            response.append(f"Showing first {len(preview_results)} unique contacts:\n")
        else:
            preview_results = unique_results
            if len(categories) > 1:
                mode_desc = "ALL" if filter_mode == "all" else "ANY"
                response = [f"Found *{total_count} records* ({unique_count} unique contacts) with {mode_desc} of categories: {', '.join(categories)}:\n"]
            else:
                actual_category = results[0].category if results else categories[0]
                response = [f"Found *{total_count} records* ({unique_count} unique contacts) in {actual_category} category:\n"]

        # Build preview
        for i, person in enumerate(preview_results, 1):
            name_display = f"{person.first_name} {person.last_name}"
            email = person.email_address or person.resolved_email or "N/A"
            phone = person.mobile_phone or person.direct_phone or "N/A"

            response.append(
                f"{i}. *{name_display}*\n"
                f"Company: {person.company_name}\n"
                f"Email: {email}\n"
                f"Phone: {phone}\n"
                f"Category: {person.category}"
            )

        return "\n\n".join(response)

    except Exception:
        logger.exception("search_customers_by_category")
        return _user_safe_tool_message("category search")
    finally:
        session.close()


# ---------------------------------------------------------------------------
# @tool get_category_analytics
# ---------------------------------------------------------------------------
@tool
def get_category_analytics(
    categories: Optional[str] = None,
    config: Annotated[RunnableConfig, InjectedToolArg] = None
) -> str:
    """Get revenue and customer analytics by category. Supports single category, multiple categories
    for comparison, or all categories.

    Args:
        categories: Category name(s) comma-separated, or None/"all" for all categories.

    Returns:
        Revenue statistics, customer counts, and comparisons.
    """
    session = get_db_session()
    data_source = config.get("configurable", {}).get("data_source", "zoom-info") if config else "zoom-info"
    try:
        # Resolve data_source → FK id
        ds_id = get_data_source_id(session, data_source) if data_source else None

        # Single efficient GROUP BY query — avoids N+1 pattern
        agg_query = (
            session.query(
                Buyer.category,
                func.count(Buyer.id).label("cnt"),
                func.sum(Buyer.revenue).label("rev")
            )
        )
        if ds_id:
            agg_query = agg_query.filter(Buyer.data_source_id == ds_id)
        agg_rows = agg_query.group_by(Buyer.category).all()

        # Build lookup: lowercase category → (actual_name, count, revenue)
        db_cat_map = {
            row.category.lower(): (row.category, row.cnt, int(row.rev or 0))
            for row in agg_rows
            if row.category
        }

        # Grand totals across ALL categories
        grand_total_revenue = sum(v[2] for v in db_cat_map.values())
        grand_total_customers = sum(v[1] for v in db_cat_map.values())

        # Determine which categories to report on
        if not categories or categories.lower() == "all":
            categories_to_query = [v[0] for v in db_cat_map.values()]
        else:
            categories_to_query = [cat.strip() for cat in categories.split(",")]

        # Map requested categories to DB rows (case-insensitive partial match)
        results = []
        for cat_name in categories_to_query:
            cat_lower = cat_name.lower()
            match = db_cat_map.get(cat_lower)
            if not match:
                match = next(
                    (v for k, v in db_cat_map.items() if cat_lower in k or k in cat_lower),
                    None
                )
            if match:
                results.append(match)

        if not results:
            return "No data found for the specified category/categories."

        # Queried subset totals
        queried_customers = sum(count for _, count, _ in results)
        queried_revenue = sum(revenue for _, _, revenue in results)

        # Sort by revenue descending
        sorted_results = sorted(results, key=lambda x: x[2], reverse=True)

        if len(sorted_results) == 1:
            category, count, revenue = sorted_results[0]
            avg_revenue = revenue / count if count > 0 and revenue else 0
            pct_of_total = (revenue / grand_total_revenue * 100) if grand_total_revenue > 0 and revenue else 0

            response = [
                f"*{category} Revenue Stats*\n",
                f"Revenue: ${revenue:,}" if revenue else "Revenue: $0",
                f"Customers: {count}",
                f"Avg per Customer: ${avg_revenue:,.0f}" if avg_revenue > 0 else "Avg per Customer: $0",
                f"Share of Total Revenue: {pct_of_total:.1f}% (across all categories)"
            ]
            return "\n".join(response)

        else:
            is_subset = bool(categories and categories.lower() != "all" and len(categories_to_query) > 1)
            is_all = not categories or categories.lower() == "all"

            if is_subset:
                response = ["*Revenue Comparison*\n"]
            else:
                response = ["*All Categories Overview*\n"]

            for category, count, revenue in sorted_results:
                avg_revenue = revenue / count if count > 0 and revenue else 0
                pct_of_total = (revenue / grand_total_revenue * 100) if grand_total_revenue > 0 and revenue else 0
                revenue_millions = revenue / 1_000_000 if revenue else 0

                response.append(
                    f"*{category}:*\n"
                    f"Revenue: ${revenue_millions:.2f}M ({pct_of_total:.1f}% of total)\n"
                    f"Customers: {count}\n"
                    f"Avg: ${avg_revenue:,.0f}"
                )

            if is_all:
                response.append(
                    f"\n*Totals:*\n"
                    f"Total Revenue: ${grand_total_revenue:,}\n"
                    f"Total Customers: {grand_total_customers}"
                )
            else:
                response.append(
                    f"\n*Queried Subset:*\n"
                    f"Combined Revenue: ${queried_revenue:,} ({queried_revenue / grand_total_revenue * 100:.1f}% of all revenue)\n"
                    f"Combined Customers: {queried_customers}\n"
                    f"*Grand Total (all categories):* ${grand_total_revenue:,}"
                )

            # 2-category comparison insight
            if len(sorted_results) == 2 and is_subset:
                cat1, count1, rev1 = sorted_results[0]
                cat2, count2, rev2 = sorted_results[1]
                if rev1 and rev2 and rev1 > rev2 and rev2 > 0:
                    diff_pct = ((rev1 - rev2) / rev2 * 100)
                    response.append(
                        f"\n*Insight:* {cat1} generates {diff_pct:.0f}% more revenue than {cat2}"
                    )

            return "\n\n".join(response)

    except Exception:
        logger.exception("get_category_analytics")
        return _user_safe_tool_message("category analytics")
    finally:
        session.close()


# ---------------------------------------------------------------------------
# @tool get_icp_info
# ---------------------------------------------------------------------------
@tool
def get_icp_info(
    category: str,
    config: Annotated[RunnableConfig, InjectedToolArg] = None
) -> str:
    """Get ICP (Ideal Customer Persona) profile for a category: personas, clusters, ICP analysis,
    affinity data, messaging recommendations, stadium distance, and upsell/cross-sell likelihood.

    NOTE: Statistical audience data (demographics, interests, income, behavioral) is NOT included here.
    Use get_enriched_insights() for those questions instead.

    Args:
        category: ICP category name (e.g., "Season Ticket", "Suite Lease", "Flex", "SGB")

    Returns:
        ICP profile JSON with personas, clusters, icp_analysis, affinity, messaging,
        stadium_distance, cross_sell_likelihood, and market_context.
        Does NOT include enriched_insights or detected_schema (use get_enriched_insights).
    """
    import json

    # Normalize category name
    category = category.strip().title()
    if category.endswith('s'):
        category = category[:-1]  # Remove plural

    session = get_db_session()
    data_source = config.get("configurable", {}).get("data_source", "zoom-info") if config else "zoom-info"
    try:
        query = session.query(ICPTemplate).filter(ICPTemplate.category.ilike(f"%{category}%"))

        # Resolve data_source → FK id
        if data_source:
            ds_id = get_data_source_id(session, data_source)
            if ds_id:
                query = query.filter(ICPTemplate.data_source_id == ds_id)

        icp = query.first()

        if not icp:
            source_suffix = f" for '{data_source}'" if data_source else ""
            return f"No ICP template found for category '{category}'{source_suffix}."

        # Read cross_sell likelihood from icp_analysis JSONB if available
        cross_sell = {}
        if icp.icp_analysis and isinstance(icp.icp_analysis, dict):
            cross_sell = icp.icp_analysis.get("cross_sell_likelihood", {})

        # Build ICP profile — enriched_insights and detected_schema intentionally excluded.
        icp_data = {
            "category or audience name": icp.category,
            "market_context": icp.market_context if icp.market_context else "",
            "personas": icp.personas if icp.personas else [],
            # "clusters": icp.clusters if icp.clusters else [],
            "icp_analysis": icp.icp_analysis if icp.icp_analysis else {},
            # "merchandise_affinity": icp.merchandise_affinity_data if icp.merchandise_affinity_data else {},
            # "food_beverage_affinity": icp.food_beverage_affinity_data if icp.food_beverage_affinity_data else {},
            "messaging_recommendations": icp.messaging_recommendations_data if icp.messaging_recommendations_data else {},
            "stadium_distance": icp.stadium_distance_data if icp.stadium_distance_data else {},
            "cross_sell_likelihood/upsell_likelihood": cross_sell,
        }

        return json.dumps(icp_data, indent=2)

    except Exception:
        logger.exception("get_icp_info")
        return _user_safe_tool_message("ICP information lookup")
    finally:
        session.close()


# ---------------------------------------------------------------------------
# @tool remove_icp_persona_trait
# ---------------------------------------------------------------------------
@tool
def remove_icp_persona_trait(
    category: str,
    persona_name: str,
    trait_name: str,
    trait_value: Optional[str] = None,
    pipeline_run_id: Optional[str] = None,
    reach_n: int = 2,
    balanced_n: int = 3,
    precision_n: int = 4,
    config: Annotated[RunnableConfig, InjectedToolArg] = None,
) -> str:
    """Remove trait(s) from a persona inside ICPTemplate.personas JSON.

    This updates the `icp_template` row for the configured data source, defaulting to the latest
    pipeline run for that category.

    After removal, the persona's `expressions` are rebuilt as OR-joined cluster_hash tokens,
    ordered by trait lift (top N hashes per expression tier).

    Matching behavior:
      - If `trait_value` is omitted, ALL traits whose `name` equals `trait_name` are removed
        (use for single-valued traits like `family_purchases_total_spend`).
      - If `trait_value` is provided, only traits where BOTH `name == trait_name` AND
        `value == trait_value` are removed. Use this for multi-valued traits such as `topic`,
        `intent`, `affinity`, `subcategory` (e.g. remove `topic = ">>Hybrid"` without
        touching other `topic` entries like Redfin / Zillow).

    Args:
        category: ICP category (same style as get_icp_info; partial ilike match + internal normalization)
        persona_name: Persona name to edit (case/whitespace insensitive match)
        trait_name: Trait `name` field to remove (e.g. "topic", "family_purchases_total_spend")
        trait_value: Optional specific value to match within `trait_name`. Required when
            a persona has multiple traits sharing the same `name` and you want to remove
            exactly one of them.
        pipeline_run_id: Optional explicit pipeline run id; if omitted, uses latest inferred run
        reach_n/balanced_n/precision_n: how many top cluster_hash tokens to include per expression tier
    """
    import json

    category_label = _normalize_icp_category_label(category)
    data_source = config.get("configurable", {}).get("data_source", "zoom-info") if config else "zoom-info"

    session = get_db_session()
    try:
        icp = _get_icp_template_for_category_edit(
            session,
            category=category_label,
            data_source=data_source,
            pipeline_run_id=pipeline_run_id,
        )
        if not icp:
            source_suffix = f" for '{data_source}'" if data_source else ""
            return f"No ICP template found for category '{category_label}'{source_suffix}."

        personas = _as_personas_list(icp.personas)
        if personas is None:
            return "ICP personas data is missing or not a list; nothing to update."

        personas_copy = copy.deepcopy(personas)
        p_idx = _find_persona_index(personas_copy, persona_name)
        if p_idx is None:
            return f"No persona named '{persona_name}' found for category '{icp.category}'."

        persona = personas_copy[p_idx]
        key_traits = persona.get("key_traits")
        if not isinstance(key_traits, list):
            key_traits = []
            persona["key_traits"] = key_traits

        def _matches(t: Any) -> bool:
            if not (isinstance(t, dict) and t.get("name") == trait_name):
                return False
            if trait_value is None:
                return True
            # Coerce both sides to string for robust compare
            # (values may be bools, numbers, or category strings).
            return str(t.get("value")) == str(trait_value)

        before = len(key_traits)
        removed_traits = [t for t in key_traits if _matches(t)]
        key_traits[:] = [t for t in key_traits if not _matches(t)]
        removed = before - len(key_traits)
        if removed == 0:
            qualifier = f" with value '{trait_value}'" if trait_value is not None else ""
            return (
                f"Trait '{trait_name}'{qualifier} not found on persona "
                f"'{persona_name}' for category '{icp.category}'."
            )

        persona["expressions"] = _rebuild_expressions_or(
            persona.get("key_traits"),
            reach_n=reach_n,
            balanced_n=balanced_n,
            precision_n=precision_n,
        )

        # ── Cluster cleanup ────────────────────────────────────────────────
        # If a removed trait's cluster_hash is no longer referenced by any
        # remaining persona's key_traits in this ICP, also purge it from
        # ICPTemplate.clusters so downstream audience/lead generation does
        # not keep using the removed trait. If at least one persona still
        # uses the cluster_hash, leave the cluster row alone.
        removed_hashes = {
            str(t.get("cluster_hash")).strip()
            for t in removed_traits
            if isinstance(t, dict) and isinstance(t.get("cluster_hash"), str) and t.get("cluster_hash").strip()
        }
        orphaned_hashes: list[str] = []
        kept_shared_hashes: list[str] = []

        if removed_hashes:
            still_referenced: set[str] = set()
            for p in personas_copy:
                if not isinstance(p, dict):
                    continue
                for t in p.get("key_traits") or []:
                    if not isinstance(t, dict):
                        continue
                    h = t.get("cluster_hash")
                    if isinstance(h, str) and h.strip():
                        still_referenced.add(h.strip())

            for h in removed_hashes:
                if h in still_referenced:
                    kept_shared_hashes.append(h)
                else:
                    orphaned_hashes.append(h)

            if orphaned_hashes and isinstance(icp.clusters, list):
                clusters_copy = copy.deepcopy(icp.clusters)
                orphan_set = set(orphaned_hashes)
                new_clusters = [
                    c for c in clusters_copy
                    if not (
                        isinstance(c, dict)
                        and isinstance(c.get("cluster_hash"), str)
                        and c.get("cluster_hash").strip() in orphan_set
                    )
                ]
                if len(new_clusters) != len(clusters_copy):
                    icp.clusters = new_clusters
                    # JSONB columns: SQLAlchemy can miss in-place changes; force dirty.
                    flag_modified(icp, "clusters")

        icp.personas = personas_copy
        # JSONB columns: SQLAlchemy can miss in-place changes; force dirty.
        flag_modified(icp, "personas")
        session.add(icp)
        session.commit()
        session.refresh(icp)

        return json.dumps(
            {
                "ok": True,
                "action": "remove_trait",
                "icp_id": icp.id,
                "data_source": data_source,
                "category": icp.category,
                "pipeline_run_id": icp.pipeline_run_id,
                "persona_name": persona.get("name"),
                "trait_name": trait_name,
                "trait_value": trait_value,
                "removed_count": removed,
                "remaining_traits": len(persona.get("key_traits") or []),
                "expressions": persona.get("expressions") or {},
                "orphaned_cluster_hashes_removed": orphaned_hashes,
                "cluster_hashes_kept_shared_with_other_personas": kept_shared_hashes,
            },
            indent=2,
        )
    except Exception:
        logger.exception("remove_icp_persona_trait")
        try:
            session.rollback()
        except Exception:
            pass
        return _user_safe_tool_message("ICP persona trait removal")
    finally:
        session.close()


# ---------------------------------------------------------------------------
# @tool copy_icp_persona_trait
# ---------------------------------------------------------------------------
@tool
def copy_icp_persona_trait(
    category: str,
    source_persona_name: str,
    target_persona_name: str,
    trait_name: str,
    move: bool = False,
    pipeline_run_id: Optional[str] = None,
    reach_n: int = 2,
    balanced_n: int = 3,
    precision_n: int = 4,
    config: Annotated[RunnableConfig, InjectedToolArg] = None,
) -> str:
    """Copy (or move) a trait object from one persona's key_traits to another within ICPTemplate.personas JSON.

    This updates the `icp_template` row for the configured data source, defaulting to the latest
    pipeline run for that category.

    If the target persona already contains a trait with the same `name`, the operation is skipped.

    After changes, `expressions` for each affected persona are rebuilt as OR-joined cluster_hash tokens,
    ordered by trait lift (top N hashes per expression tier).

    Args:
        category: ICP category (same style as get_icp_info)
        source_persona_name: Persona to copy from
        target_persona_name: Persona to copy into
        trait_name: Trait `name` field to copy
        move: If True, remove the trait from the source persona after a successful copy
        pipeline_run_id: Optional explicit pipeline run id; if omitted, uses latest inferred run
        reach_n/balanced_n/precision_n: how many top cluster_hash tokens to include per expression tier
    """
    import json

    category_label = _normalize_icp_category_label(category)
    data_source = config.get("configurable", {}).get("data_source", "zoom-info") if config else "zoom-info"

    session = get_db_session()
    try:
        icp = _get_icp_template_for_category_edit(
            session,
            category=category_label,
            data_source=data_source,
            pipeline_run_id=pipeline_run_id,
        )
        if not icp:
            source_suffix = f" for '{data_source}'" if data_source else ""
            return f"No ICP template found for category '{category_label}'{source_suffix}."

        personas = _as_personas_list(icp.personas)
        if personas is None:
            return "ICP personas data is missing or not a list; nothing to update."

        personas_copy = copy.deepcopy(personas)
        s_idx = _find_persona_index(personas_copy, source_persona_name)
        t_idx = _find_persona_index(personas_copy, target_persona_name)
        if s_idx is None:
            return f"No source persona named '{source_persona_name}' found for category '{icp.category}'."
        if t_idx is None:
            return f"No target persona named '{target_persona_name}' found for category '{icp.category}'."
        if s_idx == t_idx:
            return "Source and target persona are the same; nothing to do."

        source_persona = personas_copy[s_idx]
        target_persona = personas_copy[t_idx]

        src_traits = source_persona.get("key_traits")
        if not isinstance(src_traits, list):
            return f"Source persona '{source_persona_name}' has no key_traits list to copy from."

        trait_obj = next((t for t in src_traits if isinstance(t, dict) and t.get("name") == trait_name), None)
        if trait_obj is None:
            return f"Trait '{trait_name}' not found on source persona '{source_persona_name}'."

        tgt_traits = target_persona.get("key_traits")
        if not isinstance(tgt_traits, list):
            tgt_traits = []
            target_persona["key_traits"] = tgt_traits

        if any(isinstance(t, dict) and t.get("name") == trait_name for t in tgt_traits):
            return (
                f"Target persona '{target_persona_name}' already contains trait '{trait_name}'. "
                "No changes made."
            )

        tgt_traits.append(copy.deepcopy(trait_obj))

        if move:
            src_traits[:] = [t for t in src_traits if not (isinstance(t, dict) and t.get("name") == trait_name)]

        source_persona["expressions"] = _rebuild_expressions_or(
            source_persona.get("key_traits"),
            reach_n=reach_n,
            balanced_n=balanced_n,
            precision_n=precision_n,
        )
        target_persona["expressions"] = _rebuild_expressions_or(
            target_persona.get("key_traits"),
            reach_n=reach_n,
            balanced_n=balanced_n,
            precision_n=precision_n,
        )

        icp.personas = personas_copy
        # JSONB columns: SQLAlchemy can miss in-place changes; force dirty.
        flag_modified(icp, "personas")
        session.add(icp)
        session.commit()
        session.refresh(icp)

        return json.dumps(
            {
                "ok": True,
                "action": "move_trait" if move else "copy_trait",
                "icp_id": icp.id,
                "data_source": data_source,
                "category": icp.category,
                "pipeline_run_id": icp.pipeline_run_id,
                "source_persona": source_persona.get("name"),
                "target_persona": target_persona.get("name"),
                "trait_name": trait_name,
                "moved": bool(move),
                "source_trait_count": len(source_persona.get("key_traits") or []),
                "target_trait_count": len(target_persona.get("key_traits") or []),
                "source_expressions": source_persona.get("expressions") or {},
                "target_expressions": target_persona.get("expressions") or {},
            },
            indent=2,
        )
    except Exception:
        logger.exception("copy_icp_persona_trait")
        try:
            session.rollback()
        except Exception:
            pass
        return _user_safe_tool_message("ICP persona trait copy/move")
    finally:
        session.close()


# ---------------------------------------------------------------------------
# @tool get_enriched_insights
# ---------------------------------------------------------------------------
@tool
def get_enriched_insights(
    category: str,
    section: Optional[str] = None,
    config: Annotated[RunnableConfig, InjectedToolArg] = None
) -> str:
    """Get enriched statistical audience insights for an ICP category.

    Use this tool for data-driven questions about the audience:
    demographics, age, gender, income, interests, sports affinity,
    behavioral patterns, household data, lifestyle, purchase behavior, etc.

    Args:
        category: ICP category name (e.g., "Season Ticket", "Suite Lease", "Group Discount")
        section: Optional section to retrieve. Leave None for all sections.
                 Available sections:
                   "summary"           - total profiles, workflow info
                   "financial"         - income, credit ratings, investor rate, donations
                   "household"         - net worth, home ownership, household income
                   "interests"         - all 48 interest categories with counts/percentages
                   "sports"            - sports-only subset of interests (football, baseball,
                                         basketball, hockey, golf, soccer, nascar, fishing, etc.)
                   "lifestyle"         - investors, pet ownership, health conscious, travelers
                   "political"         - party affiliations, contributor rate
                   "behavioral"        - charitable giving, donation frequency, top causes
                   "demographics"      - age, gender, generation, education, marital status,
                                         religion, ethnicity
                   "firmographics"     - occupation categories
                   "purchase_behavior" - top purchase categories
                   "content_consumption" - reading habits, magazine subscriptions

    Returns:
        Formatted text with the requested insights data.
    """
    # Normalize category
    category = category.strip().title()
    if category.endswith('s'):
        category = category[:-1]

    session = get_db_session()
    data_source = config.get("configurable", {}).get("data_source", "zoom-info") if config else "zoom-info"
    try:
        query = session.query(ICPTemplate).filter(ICPTemplate.category.ilike(f"%{category}%"))

        # Resolve data_source → FK id
        if data_source:
            ds_id = get_data_source_id(session, data_source)
            if ds_id:
                query = query.filter(ICPTemplate.data_source_id == ds_id)

        icp = query.first()

        if not icp:
            source_suffix = f" for '{data_source}'" if data_source else ""
            return f"No ICP template found for category '{category}'{source_suffix}."

        insights = icp.enriched_insights
        if not insights:
            return f"No enriched insights available for category '{category}'."

        total_raw = insights.get("summary", {}).get("total_profiles")
        try:
            total = int(total_raw) if total_raw is not None else 0
        except (TypeError, ValueError):
            total = 0
        cat_label = icp.category

        # Helper to format a distribution dict as a bullet list
        def fmt_dist(dist: dict, label: str) -> list:
            lines = [f"*{label}:*"]
            for k, v in sorted(dist.items(), key=lambda x: x[1].get("count", 0), reverse=True):
                lines.append(f"  - {k}: {v.get('count', 0):,} ({v.get('percentage', '?')})")
            return lines

        # Section: sports (virtual — filtered from interests)
        if section and section.lower() == "sports":
            top_interests = insights.get("interests", {}).get("top_interests", {})
            lines = [f"*Sports & Activity Affinity — {cat_label}* ({total:,} profiles)\n"]
            for group_name, keys in _SPORTS_INTEREST_KEYS.items():
                group_lines = []
                for k in keys:
                    if k in top_interests:
                        d = top_interests[k]
                        group_lines.append(f"  - {k}: {d.get('count', 0):,} ({d.get('percentage', '?')})")
                if group_lines:
                    lines.append(f"*{group_name}:*")
                    lines.extend(group_lines)
            return "\n".join(lines)

        # Section dispatcher
        requested = section.lower() if section else None
        output_lines = [f"*Enriched Insights — {cat_label}* ({total:,} profiles)\n"]

        def should_include(s):
            return requested is None or requested == s

        if should_include("summary"):
            s = insights.get("summary", {})
            tp_raw = s.get("total_profiles")
            try:
                tp_int = int(tp_raw) if tp_raw is not None else None
            except (TypeError, ValueError):
                tp_int = None
            tp_str = f"{tp_int:,}" if tp_int is not None else "N/A"
            output_lines += ["*Summary:*", f"  Total Profiles: {tp_str}", ""]

        if should_include("financial"):
            f = insights.get("financial", {})
            output_lines += [
                "*Financial:*",
                f"  Investor Rate: {f.get('investor_rate', 'N/A')}",
                f"  Charitable Donor Rate: {f.get('charitable_donor_rate', 'N/A')}",
                f"  Credit Card Ownership: {f.get('credit_card_ownership', 'N/A')}",
            ]
            mc_income = f.get("most_common_income", [])
            if mc_income:
                output_lines.append(f"  Most Common Income: {mc_income[0]} ({mc_income[1]:,} people)")
            income_dist = f.get("income_distribution", {})
            if income_dist:
                output_lines += fmt_dist(income_dist, "Income Distribution")
            credit = f.get("credit_ratings", {})
            if credit:
                output_lines += fmt_dist(credit, "Credit Ratings")
            output_lines.append("")

        if should_include("household"):
            h = insights.get("household", {})
            output_lines += [
                "*Household:*",
                f"  Home Ownership Rate: {h.get('home_ownership_rate', 'N/A')}",
                f"  Families with Children: {h.get('families_with_children', 'N/A')}",
            ]
            mc_nw = h.get("most_common_net_worth", [])
            if mc_nw:
                output_lines.append(f"  Most Common Net Worth: {mc_nw[0]} ({mc_nw[1]:,} people)")
            nw_dist = h.get("net_worth_distribution", {})
            if nw_dist:
                output_lines += fmt_dist(nw_dist, "Net Worth Distribution")
            output_lines.append("")

        if should_include("interests"):
            interests_data = insights.get("interests", {})
            top = interests_data.get("top_interests", {})
            mp = interests_data.get("most_popular_interest", [])
            output_lines += ["*Interests:*", f"  Total Unique Interests: {interests_data.get('total_unique_interests', 'N/A')}"]
            if mp:
                output_lines.append(f"  Most Popular: {mp[0]} ({mp[1]:,})")
            for k, v in sorted(top.items(), key=lambda x: x[1].get("count", 0), reverse=True):
                output_lines.append(f"  - {k}: {v.get('count', 0):,} ({v.get('percentage', '?')})")
            output_lines.append("")

        if should_include("lifestyle"):
            lf = insights.get("lifestyle", {})
            output_lines += [
                "*Lifestyle:*",
                f"  Investors: {lf.get('investors', 'N/A')}",
                f"  Pet Ownership: {lf.get('pet_ownership', 'N/A')}",
                f"  Health Conscious: {lf.get('health_conscious', 'N/A')}",
                f"  Vacation Travelers: {lf.get('vacation_travelers', 'N/A')}",
                ""
            ]

        if should_include("political"):
            p = insights.get("political", {})
            output_lines += [
                "*Political:*",
                f"  Political Contributor Rate: {p.get('political_contributor_rate', 'N/A')}",
                f"  Most Common Affiliation: {p.get('most_common_affiliation') or 'N/A'}",
                ""
            ]

        if should_include("behavioral"):
            beh = insights.get("behavioral", {}).get("charitable_behavior", {})
            output_lines += ["*Behavioral — Charitable:*", f"  Active Donor Rate: {beh.get('active_donor_rate', 'N/A')}"]
            msc = beh.get("most_supported_cause", [])
            if msc:
                output_lines.append(f"  Most Supported Cause: {msc[0]} ({msc[1]:,})")
            causes = beh.get("top_causes_supported", {})
            if causes:
                output_lines += fmt_dist(causes, "Top Causes Supported")
            output_lines.append("")

        if should_include("demographics"):
            d = insights.get("demographics", {})
            gd = d.get("gender_distribution", {})
            output_lines += ["*Demographics:*"]
            if gd:
                output_lines.append("  Gender:")
                for g, v in gd.items():
                    output_lines.append(f"    - {g}: {v.get('count', 0):,} ({v.get('percentage', '?')})")
            ms = d.get("marital_status", {})
            if ms:
                output_lines.append("  Marital Status:")
                for k, v in ms.items():
                    output_lines.append(f"    - {k}: {v.get('count', 0):,} ({v.get('percentage', '?')})")
            age = d.get("age_insights", {})
            if age:
                output_lines.append(f"  Average Age: {age.get('average_age_estimate', 'N/A')}")
                by_gen = age.get("by_generation", {})
                if by_gen:
                    output_lines.append("  By Generation:")
                    for gen, v in sorted(by_gen.items()):
                        output_lines.append(
                            f"    - {gen}: {v.get('count', 0):,} ({v.get('percentage', '?')}) — avg age {v.get('avg_age', '?')}"
                        )
            edu = d.get("education_levels", {})
            if edu:
                output_lines += fmt_dist(edu, "Education Levels")
            output_lines.append("")

        if should_include("firmographics"):
            firm = insights.get("firmographics", {})
            occ = firm.get("occupation_categories", {})
            output_lines += ["*Firmographics:*"]
            if occ:
                output_lines += fmt_dist(occ, "Occupation Categories")
            else:
                output_lines.append("  No occupation data available.")
            output_lines.append("")

        if should_include("purchase_behavior"):
            pb = insights.get("purchase_behavior", {})
            top_p = pb.get("top_purchases", {})
            mc_p = pb.get("most_common_purchase", [])
            output_lines += ["*Purchase Behavior:*"]
            if mc_p:
                output_lines.append(f"  Most Common Purchase: {mc_p[0]} ({mc_p[1]:,})")
            if top_p:
                output_lines += fmt_dist(top_p, "Top Purchases")
            output_lines.append("")

        if should_include("content_consumption"):
            cc = insights.get("content_consumption", {})
            output_lines += [
                "*Content Consumption:*",
                f"  Avid Reader Rate: {cc.get('avid_reader_rate', 'N/A')}",
                f"  Magazine Subscriber Rate: {cc.get('magazine_subscriber_rate', 'N/A')}",
                ""
            ]

        if requested and requested not in (
            "summary", "financial", "household", "interests", "lifestyle",
            "political", "behavioral", "demographics", "firmographics",
            "purchase_behavior", "content_consumption", "sports"
        ):
            return (
                f"Unknown section '{section}'. Valid sections: summary, financial, household, "
                "interests, sports, lifestyle, political, behavioral, demographics, "
                "firmographics, purchase_behavior, content_consumption"
            )

        return "\n".join(output_lines)

    except Exception:
        logger.exception("get_enriched_insights")
        return _user_safe_tool_message("insights")
    finally:
        session.close()


# ---------------------------------------------------------------------------
# @tool get_leads
# ---------------------------------------------------------------------------
@tool
def get_leads(
    category: Optional[str] = None,
    lead_source: str = "all",
    min_score: Optional[float] = None,
    persona: Optional[str] = None,
    limit: Optional[int] = None,
    export_csv: bool = False,
    config: Annotated[RunnableConfig, InjectedToolArg] = None
) -> str:
    """List leads already stored in the database (uploaded CSVs and/or past audience generation).

    This does NOT create new leads. For producing new prospects from personas, use audience
    lead generation after confirming category and persona names from the ICP lookup.

    Args:
        category: Filter by category (e.g., "Suite Lease", "Flex", "SGB")
        lead_source: "uploaded" (scored CSV leads), "Audience AI" (generated audience leads), or "all" (default)
        min_score: Minimum score for uploaded leads (0-100, only applies to lead_source="uploaded")
        persona: Filter by persona name (only applies to lead_source="Audience AI")
        limit: Maximum results in preview. Use None for ALL results.
        export_csv: Set True to always generate a CSV download link, regardless of result count.
                    CSV is also auto-generated when result count exceeds {CSV_AUTO_EXPORT_THRESHOLD}.

    Returns:
        Markdown with GFM pipe tables for preview rows (uploaded vs Audience AI columns differ).
        Large sets also include a CSV download link.
    """
    # Determine if we should fetch all results
    fetch_all = (limit is None or limit == 0)
    preview_limit = 5 if fetch_all else (limit if limit else 5)

    data_source = config.get("configurable", {}).get("data_source", "zoom-info") if config else "zoom-info"
    session = get_db_session()

    try:
        results = []

        # Resolve data source FK
        ds_id = get_data_source_id(session, data_source) if data_source else None
        db_limit = None if fetch_all else preview_limit

        # Query uploaded leads
        if lead_source in ["all", "uploaded"]:
            q = session.query(Lead).filter(
                Lead.lead_source == "uploaded",
                Lead.is_deleted == False  # noqa: E712
            )
            if ds_id:
                q = q.filter(Lead.data_source_id == ds_id)
            if category:
                q = q.filter(Lead.category.ilike(f"%{category}%"))
            # Apply min_score in SQL so LIMIT doesn't filter out qualifying rows.
            if min_score is not None:
                q = q.filter(Lead.best_segment_score >= float(min_score))
            q = q.order_by(Lead.created_at.desc())
            if db_limit:
                q = q.limit(db_limit)

            for p in q.all():
                emails = [e for e in [p.email or p.email1, p.email2, p.email3] if e]
                phones = [ph for ph in [p.phone or p.phone1, p.phone2, p.phone3] if ph]
                results.append({
                    "source": "uploaded",
                    "name": f"{p.first_name or ''} {p.last_name or ''}".strip() or "N/A",
                    "emails": emails if emails else ["N/A"],
                    "phones": phones if phones else ["N/A"],
                    "company": p.company_name or "N/A",
                    "category": p.category,
                    "score": f"{p.best_segment_score:.1f}%" if p.best_segment_score else "N/A",
                    "contacted": "Yes" if p.is_contacted else "No"
                })

        # Query Audience AI leads (apply persona in SQL — LIMIT must run after persona filter).
        if lead_source in ["all", "Audience AI"]:
            q = session.query(Lead).filter(
                Lead.lead_source == "Audience AI",
                Lead.is_deleted == False  # noqa: E712
            )
            if ds_id:
                q = q.filter(Lead.data_source_id == ds_id)
            if category:
                q = q.filter(Lead.category.ilike(f"%{category}%"))
            if persona:
                term = persona.strip()
                if term:
                    q = q.filter(Lead.persona.ilike(f"%{term}%"))
            q = q.order_by(Lead.created_at.desc())
            if db_limit:
                q = q.limit(db_limit)

            for nl in q.all():
                first_name = nl.first_name or ""
                last_name = nl.last_name or ""
                if not first_name and nl.name and isinstance(nl.name, dict):
                    first_name = nl.name.get("first_name", "")
                    last_name = nl.name.get("last_name", "") or ""
                display_name = f"{first_name} {last_name}".strip() or "N/A"
                emails = [e for e in [nl.email or nl.email1, nl.email2, nl.email3] if e]
                phones = [ph for ph in [nl.phone or nl.phone1, nl.phone2, nl.phone3] if ph]
                results.append({
                    "source": "Audience AI",
                    "person_id": nl.person_id,
                    "name": display_name,
                    "emails": emails if emails else ["N/A"],
                    "phones": phones if phones else ["N/A"],
                    "category": nl.category,
                    "persona": nl.persona or "N/A",
                    "contacted": "Yes" if nl.is_contacted else "No"
                })

        if not results:
            filters_applied = []
            if category:
                filters_applied.append(f"category '{category}'")
            if min_score:
                filters_applied.append(f"min score {min_score}%")
            if persona:
                filters_applied.append(f"persona '{persona}'")
            filter_msg = " with " + ", ".join(filters_applied) if filters_applied else ""
            return f"No {lead_source} leads found{filter_msg}."

        total_count = len(results)

        # Decide whether to generate CSV
        should_export = export_csv or total_count > CSV_AUTO_EXPORT_THRESHOLD or fetch_all

        if should_export:
            csv_data = []
            for lead in results:
                csv_row = {
                    "source": lead["source"],
                    "name": lead["name"],
                    "email": ", ".join(lead["emails"]),
                    "phone": ", ".join(lead["phones"]),
                    "category": lead["category"],
                    "contacted": lead["contacted"]
                }
                if lead["source"] == "uploaded":
                    csv_row["company"] = lead["company"]
                    csv_row["score"] = lead["score"]
                else:
                    csv_row["person_id"] = lead["person_id"]
                    csv_row["persona"] = lead["persona"]
                csv_data.append(csv_row)

            csv_url = export_to_csv(csv_data, "leads", config)
            preview_results = results[:preview_limit]
            table_md = _format_leads_preview_tables(preview_results)
            parts = [
                f"Found **{total_count}** leads.",
                "",
                f"[Download full CSV]({csv_url})",
                "",
                f"Preview — first **{len(preview_results)}** rows:",
                "",
                table_md,
            ]
            return "\n".join(parts).strip()
        else:
            preview_results = results

        table_md = _format_leads_preview_tables(preview_results)
        parts = [
            f"Found **{total_count}** leads:",
            "",
            table_md,
        ]
        return "\n".join(parts).strip()

    except Exception:
        logger.exception("get_leads")
        return _user_safe_tool_message("leads lookup")
    finally:
        session.close()

# ---------------------------------------------------------------------------
# @tool list_available_categories
# ---------------------------------------------------------------------------
@tool
def list_available_categories(config: Annotated[RunnableConfig, InjectedToolArg] = None) -> str:
    """Get a list of all available ICP categories from the database.

    Returns:
        A list of category names found in the database for the specified source.
    """
    session = get_db_session()
    try:
        data_source = config.get("configurable", {}).get("data_source", "zoom-info") if config else "zoom-info"

        # Resolve data_source → FK id
        ds_id = get_data_source_id(session, data_source) if data_source else None

        # Categories from Buyer table
        buyer_query = session.query(Buyer.category).distinct()
        if ds_id:
            buyer_query = buyer_query.filter(Buyer.data_source_id == ds_id)
        buyer_cats = [c[0] for c in buyer_query.all() if c[0]]

        # Categories from ICPTemplate table
        icp_query = session.query(ICPTemplate.category).distinct()
        if ds_id:
            icp_query = icp_query.filter(ICPTemplate.data_source_id == ds_id)
        icp_cats = [c[0] for c in icp_query.all() if c[0]]

        all_cats = sorted(list(set(buyer_cats + icp_cats)))

        if not all_cats:
            source_msg = f" for '{data_source}'" if data_source else ""
            return f"No categories found in the database{source_msg}."

        source_header = f" in '{data_source}'" if data_source else ""
        response = [f"*Available Categories{source_header}:*\n"]
        for cat in all_cats:
            response.append(f"- {cat}")

        return "\n".join(response)
    except Exception:
        logger.exception("list_available_categories")
        return _user_safe_tool_message("category listing")
    finally:
        session.close()


# ---------------------------------------------------------------------------
# @tool generate_leads
# ---------------------------------------------------------------------------
@tool
def generate_leads(
    # Path A — persona-backed (preferred when both are known)
    category: Optional[str] = None,
    persona_name: Optional[str] = None,
    audience_name: str = "",
    strategy: str = "reach",
    # Path B — AI-built expression (use when no stored persona fits)
    expression: Optional[str] = None,
    # Optional geo override (chat-only). Resolve a place name to coordinates by
    # calling the `geocode_location` tool first, then pass its lat/lng plus a
    # radius here. All three must be supplied together; otherwise leave None and
    # the workspace's saved geo will be used.
    latitude: Optional[float] = None,
    longitude: Optional[float] = None,
    radius_miles: Optional[float] = None,
    # Common
    count: int = 50,
    config: Annotated[RunnableConfig, InjectedToolArg] = None,
) -> str:
    """Generate new leads for the user's workspace and include an immediate preview table.

    Two paths — the tool decides automatically based on what you pass:

    **Path A — Stored persona (preferred when one already exists in the workspace)**
        Pass any of `category`, `persona_name`, or a free-text `audience_name`.
        The tool resolves these to a stored persona and uses its saved expression
        for the chosen `strategy` (reach / balanced / precision).

    **Path B — AI-built expression (when no stored persona is a good fit)**
        Pass an `expression` — a boolean string of trait_hash values joined with
        OR / AND (parens allowed). Run trait search 1-3 times first to collect the
        hashes, build the expression yourself, then pass it here. `category` and
        `audience_name` are optional in this path; the tool will auto-generate a
        category label like "Custom Audience – <short-hash>" if you don't supply one.

        If this returns "entity_find failed" / "INTERNAL_ERROR", the expression
        likely exceeded External's complexity budget — retry once with a lighter
        version (fewer hashes, fewer AND groups) before reporting failure.

    **Optional geographic override** (works for both paths)
        If the user names a location ("Brownsville, TX", "Austin", "near Dallas"),
        FIRST call the `geocode_location` tool to resolve it to coordinates, then
        pass `latitude`, `longitude`, and `radius_miles` here. All three must be
        provided together; partial geo args are rejected. If you omit them, the
        workspace's default saved location will be used. For multiple locations,
        call `generate_leads` once per location.

    Args:
        category: ICP/segment name — required for Path A unless `persona_name`/
            `audience_name` are enough to fuzzy-resolve. Optional for Path B.
        persona_name: Stored persona title (Path A).
        audience_name: Free-text segment/persona phrase used as a fallback resolver
            (Path A) or as a human label (Path B).
        strategy: "reach" | "balanced" | "precision". Path A only.
        expression: Boolean expression of trait_hash tokens (Path B). When provided
            this takes priority and Path B runs.
        latitude: Optional override latitude in decimal degrees. Use the value
            returned by `geocode_location`. Requires longitude + radius_miles.
        longitude: Optional override longitude in decimal degrees. Requires
            latitude + radius_miles.
        radius_miles: Optional search radius (miles) around the override point.
            Requires latitude + longitude.
        count: Number of leads to generate (server caps apply, currently 500).

    Returns:
        Markdown summary plus a Leads table of contacts just saved.
    """
    from services import lead_service

    cfg = config.get("configurable") or {} if config else {}
    data_source = cfg.get("data_source")

    if not data_source:
        return (
            "Cannot generate leads — workspace data source is missing from runtime config."
        )

    try:
        count_i = max(1, min(int(count or 50), 500))
    except (TypeError, ValueError):
        count_i = 50
    if count_i != int(count or 50):
        logger.info("[generate_leads] count requested=%s clamped=%s", count, count_i)

    strat = (strategy or "reach").strip().lower()
    if strat not in ("reach", "balanced", "precision"):
        strat = "reach"

    an = (audience_name or "").strip()
    cat_in = (category or "").strip()
    pn = (persona_name or "").strip()
    expr_in = (expression or "").strip()

    # ── Validate geo override (all-or-nothing) ─────────────────────────────
    geo_provided = [v for v in (latitude, longitude, radius_miles) if v is not None]
    apply_geo_override = False
    geo_lat: Optional[float] = None
    geo_lng: Optional[float] = None
    geo_radius: Optional[float] = None
    if geo_provided:
        if len(geo_provided) != 3:
            return (
                "Geo override requires all three: latitude, longitude, and radius_miles. "
                "Either pass all three, or omit them to use the workspace's default location."
            )
        try:
            geo_lat = float(latitude)
            geo_lng = float(longitude)
            geo_radius = float(radius_miles)
        except (TypeError, ValueError):
            return "latitude, longitude, and radius_miles must be numeric."
        if not (-90.0 <= geo_lat <= 90.0) or not (-180.0 <= geo_lng <= 180.0):
            return "latitude must be in [-90, 90] and longitude in [-180, 180]."
        if geo_radius <= 0:
            return "radius_miles must be greater than 0."
        apply_geo_override = True

    # ── Path B: expression provided → AI-built audience ────────────────────
    if expr_in:
        session = get_db_session()
        ds_row = None
        original_geo: Optional[tuple] = None
        try:
            ds_id = get_data_source_id(session, data_source) if data_source else None
            if not ds_id:
                return f"Unknown data_source '{data_source}'."

            # Apply geo override (chat-only) by mutating the DataSource row in-session.
            if apply_geo_override:
                ds_row = session.query(DataSource).filter(DataSource.id == ds_id).first()
                if ds_row is None:
                    return f"DataSource id={ds_id} missing — cannot apply geo override."
                original_geo = (
                    ds_row.geo_latitude,
                    ds_row.geo_longitude,
                    ds_row.geo_radius_miles,
                )
                ds_row.geo_latitude = geo_lat
                ds_row.geo_longitude = geo_lng
                ds_row.geo_radius_miles = geo_radius
                session.add(ds_row)
                session.commit()
                logger.info(
                    "[generate_leads] geo override applied ds_id=%s lat=%.4f lng=%.4f radius=%s",
                    ds_id, geo_lat, geo_lng, geo_radius,
                )

            # Path B always saves leads under the fixed bucket "AI Generated".
            # The model-supplied audience_name becomes the persona label, so
            # each AI-built audience is distinguished by persona, not category.
            cat_in = "AI Generated"
            persona_label = an or "AI Audience"
            logger.info(
                "[generate_leads] Path B category=%r persona=%r",
                cat_in, persona_label,
            )

            logger.info(
                "[generate_leads] Path B expression len=%s category=%r count=%s geo_override=%s",
                len(expr_in), cat_in, count_i, apply_geo_override,
            )

            try:
                result = lead_service.generate_leads_from_expression(
                    db=session,
                    expression=expr_in,
                    category=cat_in,
                    data_source=data_source,
                    count=count_i,
                    audience_label=an or cat_in,
                    persona_label=persona_label,
                )
            except AttributeError:
                logger.error(
                    "[generate_leads] lead_service.generate_leads_from_expression "
                    "is not implemented yet."
                )
                return (
                    "Expression-based lead generation is not available in this "
                    "build. Try providing a category and persona instead."
                )

            if not isinstance(result, dict) or result.get("error"):
                err = (result or {}).get("error") if isinstance(result, dict) else None
                return f"Lead generation did not complete. {err or 'Unknown error.'}"

            generated = int(result.get("generated", 0) or 0)
            if generated <= 0:
                return result.get("message") or "No new leads could be saved."

            preview_rows = _fetch_audience_lead_dicts(
                session,
                ds_id=ds_id,
                category=cat_in,
                persona_substring="",
                limit=min(generated, 50),
            )
            preview_md = _format_audience_ai_preview_markdown(preview_rows)

            summary_lines = [
                "**Lead generation complete (AI audience)**",
                "",
                _gfm_row("Field", "Value"),
                _gfm_sep_left(2),
                _gfm_row("Generated", f"**{generated}**"),
                _gfm_row("Category", _md_cell(cat_in, 96)),
                _gfm_row("Persona", _md_cell(persona_label, 96)),
                _gfm_row("Source", "AI-built expression"),
            ]
            if apply_geo_override:
                summary_lines.append(
                    _gfm_row(
                        "Location override",
                        _md_cell(f"({geo_lat:.4f}, {geo_lng:.4f}) within {geo_radius} mi", 96),
                    )
                )
            summary_lines += [
                "",
                "Contacts are saved for this workspace. **Preview of the contacts just added** (most recent first):",
                "",
            ]
            return "\n".join(summary_lines) + "\n" + preview_md
        except Exception:
            logger.exception("[generate_leads] Path B failed")
            return _user_safe_tool_message("lead generation")
        finally:
            # Restore workspace geo even if anything above raised.
            if apply_geo_override and ds_row is not None and original_geo is not None:
                try:
                    ds_row.geo_latitude = original_geo[0]
                    ds_row.geo_longitude = original_geo[1]
                    ds_row.geo_radius_miles = original_geo[2]
                    session.add(ds_row)
                    session.commit()
                    logger.info(
                        "[generate_leads] geo override restored ds_id=%s",
                        getattr(ds_row, "id", "?"),
                    )
                except Exception:
                    logger.exception("[generate_leads] geo restore failed")
                    try:
                        session.rollback()
                    except Exception:
                        pass
            session.close()

    # ── Path A: stored persona ────────────────────────────────────────────
    if not an and not pn and not cat_in:
        return (
            "Say which segment or persona you want leads for — "
            "for example the ticket segment name and persona title from your audiences. "
            "Or pass an `expression` to generate from a custom trait expression."
        )

    session = get_db_session()
    ds_row = None
    original_geo: Optional[tuple] = None
    try:
        ds_id = get_data_source_id(session, data_source) if data_source else None

        # Apply geo override (chat-only) by mutating the DataSource row in-session.
        if apply_geo_override and ds_id:
            ds_row = session.query(DataSource).filter(DataSource.id == ds_id).first()
            if ds_row is None:
                return f"DataSource id={ds_id} missing — cannot apply geo override."
            original_geo = (
                ds_row.geo_latitude,
                ds_row.geo_longitude,
                ds_row.geo_radius_miles,
            )
            ds_row.geo_latitude = geo_lat
            ds_row.geo_longitude = geo_lng
            ds_row.geo_radius_miles = geo_radius
            session.add(ds_row)
            session.commit()
            logger.info(
                "[generate_leads] geo override applied ds_id=%s lat=%.4f lng=%.4f radius=%s",
                ds_id, geo_lat, geo_lng, geo_radius,
            )

        resolved_cat = ""
        resolved_persona = ""
        resolve_err: Optional[str] = None

        if cat_in and pn:
            resolved_cat = cat_in
            resolved_persona = pn
        elif pn and not cat_in:
            # Prefer segment hint from audience_name when the model passes segment + persona separately.
            if an:
                rc, rp, resolve_err = _resolve_audience_label_to_persona(
                    session, ds_id, pn, an
                )
            else:
                rc, rp, resolve_err = _resolve_persona_name_only(session, ds_id, pn)
            if resolve_err:
                return resolve_err
            resolved_cat = rc or ""
            resolved_persona = rp or ""
        else:
            rc, rp, resolve_err = _resolve_audience_label_to_persona(
                session,
                ds_id,
                an or pn,
                cat_in or None,
            )
            if resolve_err:
                return resolve_err
            resolved_cat = rc or ""
            resolved_persona = rp or ""

        result = lead_service.generate_leads_for_persona(
            db=session,
            category=resolved_cat,
            persona_name=resolved_persona,
            data_source=data_source,
            count=count_i,
            pipeline_run_id=None,
            strategy=strat,
        )

        if not isinstance(result, dict):
            return (
                "Lead generation did not complete. "
                "Confirm the segment and persona exist for this workspace, then try again."
            )

        err = result.get("error")
        if err:
            return (
                "Lead generation did not complete. "
                f"{err} Confirm the segment and persona exist for this workspace, then try again."
            )

        generated = int(result.get("generated", 0) or 0)
        if generated <= 0:
            return result.get("message") or (
                "No new leads could be saved for that audience right now."
            )

        persona_disp = result.get("persona") or resolved_persona or audience_name or persona_name or "—"
        rc_disp = result.get("category") or resolved_cat or cat_in or "—"
        strat_disp = result.get("strategy") or strat

        summary_lines = [
            "**Lead generation complete**",
            "",
            _gfm_row("Field", "Value"),
            _gfm_sep_left(2),
            _gfm_row("Generated", f"**{generated}**"),
            _gfm_row("Category", _md_cell(rc_disp, 96)),
            _gfm_row("Persona", _md_cell(str(persona_disp), 96)),
            _gfm_row("Strategy", _md_cell(str(strat_disp), 24)),
            "",
            "Contacts are saved for this workspace. **Preview of the contacts just added** (most recent first):",
            "",
        ]

        preview_limit = min(generated, 5)
        preview_rows = _fetch_audience_lead_dicts(
            session,
            ds_id=ds_id,
            category=str(rc_disp),
            persona_substring=str(persona_disp),
            limit=preview_limit,
        )
        preview_md = _format_audience_ai_preview_markdown(preview_rows)
        out = "\n".join(summary_lines) + "\n" + preview_md
        if not preview_md.strip():
            out += (
                "\n\n*No preview rows loaded yet — ask to list generated contacts for this persona "
                "if they do not appear on refresh.*"
            )
        return out

    except Exception:
        logger.exception("generate_leads")
        return _user_safe_tool_message("lead generation")
    finally:
        session.close()


# ---------------------------------------------------------------------------
# External MCP JSON-RPC helper (server-side, sync) + trait_get hydration
# ---------------------------------------------------------------------------
# Used by generate_icp to validate model-supplied trait_hashes against External's
# live graph and rebuild the canonical trait dicts the onboarding pipeline
# expects. We hit the MCP endpoint directly instead of going through the
# loaded LangChain tool to avoid sync→async bridging from inside a sync @tool
# (which deadlocks under uvicorn's running event loop).
def _external_auth_header() -> Optional[str]:
    """Return the Authorization header value for External MCP, mirroring external_mcp.py.

    Reads ``EXTERNAL_API_KEY`` from ``core.config`` (which loads ``.env``), with a
    direct ``os.getenv`` fallback so we don't fail if config import is delayed.
    Honors a pre-formatted ``Bearer …`` / ``Basic …`` value and auto-detects
    Basic vs Bearer when the key is just the raw token.
    """
    import base64

    api_key: Optional[str] = None
    try:
        from core.config import EXTERNAL_API_KEY as _CFG_EXTERNAL_API_KEY
        api_key = _CFG_EXTERNAL_API_KEY or None
    except Exception:
        api_key = None
    if not api_key:
        api_key = os.getenv("EXTERNAL_API_KEY") or None
    if not api_key:
        return None

    # Pre-formatted Authorization values pass through unchanged.
    if api_key.lower().startswith(("bearer ", "basic ")):
        return api_key

    scheme = (os.getenv("EXTERNAL_AUTH_SCHEME", "") or "").strip()
    if not scheme:
        # Heuristic: External keys that base64-decode to "id:secret" are Basic auth.
        try:
            padded = api_key + "=" * ((4 - (len(api_key) % 4)) % 4)
            decoded = base64.b64decode(padded, altchars=b"-_", validate=False)
            scheme = "Basic" if b":" in decoded else "Bearer"
        except Exception:
            scheme = "Bearer"

    return f"{scheme} {api_key}"


def _parse_external_sse_or_json(response: requests.Response) -> Optional[Any]:
    """Parse a External V2 response body — handles both SSE (``data: …`` chunks)
    and plain JSON-RPC. Returns the decoded ``result`` payload on success."""
    try:
        if response.status_code != 200:
            logger.warning(
                "[external-mcp] HTTP %s: %s",
                response.status_code,
                response.text[:200],
            )
            return None
        raw = response.content.decode("utf-8").strip()
        if not raw:
            return None

        # SSE responses look like: "data: {...}\n\ndata: {...}\n\n"
        if "data:" in raw:
            chunks = [c.strip() for c in raw.split("data:") if c.strip()]
            for chunk in reversed(chunks):
                try:
                    outer = _json_top.loads(chunk)
                    result = outer.get("result", {}) or {}
                    content = result.get("content", []) or []
                    if content and isinstance(content[0], dict) and "text" in content[0]:
                        try:
                            return _json_top.loads(content[0]["text"])
                        except _json_top.JSONDecodeError:
                            return content[0]["text"]
                    if result:
                        return result
                except _json_top.JSONDecodeError:
                    continue
            return None

        # Plain JSON-RPC.
        outer = _json_top.loads(raw)
        result = outer.get("result", {}) or {}
        content = result.get("content", []) or []
        if content and isinstance(content[0], dict) and "text" in content[0]:
            try:
                return _json_top.loads(content[0]["text"])
            except _json_top.JSONDecodeError:
                return content[0]["text"]
        return result or None
    except Exception:
        logger.exception("[external-mcp] _parse_external_sse_or_json failed")
        return None


def _call_external_mcp(
    tool_name: str,
    arguments: Dict[str, Any],
    *,
    timeout: float = 30.0,
) -> Tuple[Optional[Any], Optional[str]]:
    """JSON-RPC POST to External MCP. Returns ``(parsed_result, error_string)``.

    On success: ``(result, None)``. On any failure (HTTP, MCP-level, parse):
    ``(None, error_message)``.
    """
    auth = _external_auth_header()
    if not auth:
        return None, "EXTERNAL_API_KEY missing — cannot call External MCP."

    # Hardcoded External V2 MCP endpoint (intentionally not env-driven — every
    # caller in this repo uses the v2/mcp surface).
    url = "https://api.externaldata.xyz/v2/mcp"
    headers = {
        "Authorization": auth,
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
    }
    payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {"name": tool_name, "arguments": arguments},
    }
    try:
        resp = requests.post(url, headers=headers, json=payload, timeout=timeout)
    except requests.RequestException as e:
        logger.exception("[external-mcp] HTTP request to %s failed", tool_name)
        return None, f"External MCP HTTP error: {e}"

    parsed = _parse_external_sse_or_json(resp)
    if parsed is None:
        return None, f"External MCP returned no parseable result (HTTP {resp.status_code})."
    # MCP-level error surfaced inside the result envelope.
    if isinstance(parsed, dict) and parsed.get("error"):
        return None, str(parsed.get("error"))
    if isinstance(parsed, str) and "error" in parsed.lower():
        return None, parsed
    return parsed, None


# Synthetic similarity_score injected into hydrated traits. The onboarding
# pipeline only uses this for: (1) sorting trait order in the persona-gen LLM
# prompt, and (2) mapping to a 4–25 ``lift`` integer per trait. It does NOT
# filter audiences or change expression building. 0.85 places every trait in
# the lift 12–18 mid-band; the persona-gen LLM still modulates per-persona
# based on prevalence + judgment. See onboarding_service.py:240-243.
_SYNTHETIC_SIMILARITY_SCORE = 0.85


def _hydrate_traits_via_trait_get(
    trait_hashes: List[str],
    *,
    entity_type: str = "person",
) -> Tuple[List[Dict[str, Any]], List[str]]:
    """Validate + hydrate a list of trait_hash strings via a single batched
    External ``trait_get`` call.

    Returns ``(hydrated_traits, missing_hashes)``:

      - ``hydrated_traits`` are dicts in the canonical 6-field shape the
        onboarding pipeline expects: ``trait_hash, name, value, domain,
        similarity_score, prevalence``. ``similarity_score`` is synthesized
        as a neutral constant since ``trait_get`` does not return it
        (similarity is query-relative, not stored).
      - ``missing_hashes`` are hashes External could not resolve (hallucinated,
        stale, or typo'd). Caller should fail loud.

    Single-batch call: passes the entire ``trait_hashes`` array to one
    ``trait_get`` invocation rather than 40 sequential round-trips.
    """
    # Dedupe + filter to non-empty strings while preserving order.
    cleaned: List[str] = []
    seen: set[str] = set()
    for h in trait_hashes or []:
        if not isinstance(h, str):
            continue
        s = h.strip()
        if not s or s in seen:
            continue
        cleaned.append(s)
        seen.add(s)

    if not cleaned:
        return [], []

    # analytics_depth=5 is External's enforced minimum (its schema rejects
    # anything below 5). We don't actually use the heavier analytics fields
    # (predictors / discriminators / exemplars) — we only read name, value,
    # domain, prevalence — but we have to ask for at least depth=5 so the
    # call validates. Payload size is still bounded since we batch all
    # hashes into a single call.
    args = {
        "entity_type": entity_type,
        "trait_hashes": cleaned,
        "analytics_depth": 5,
    }
    logger.info(
        "[trait_get] hydrating %d hashes via External MCP (analytics_depth=5)",
        len(cleaned),
    )
    parsed, err = _call_external_mcp("trait_get", args)
    if err is not None:
        logger.error("[trait_get] External MCP returned error: %s", err)
        # Treat MCP-level error as "everything missing" so caller fails loud
        # with a recoverable message (model can re-run trait_search).
        return [], cleaned

    # External's trait_get response shape varies slightly across deployments. We
    # accept several common containers: top-level ``traits`` list, top-level
    # ``results`` list, single ``trait`` dict, or a flat list of dicts.
    candidates: List[Dict[str, Any]] = []
    if isinstance(parsed, list):
        candidates = [t for t in parsed if isinstance(t, dict)]
    elif isinstance(parsed, dict):
        for key in ("traits", "results", "data"):
            v = parsed.get(key)
            if isinstance(v, list):
                candidates = [t for t in v if isinstance(t, dict)]
                if candidates:
                    break
        if not candidates and isinstance(parsed.get("trait"), dict):
            candidates = [parsed["trait"]]

    by_hash: Dict[str, Dict[str, Any]] = {}
    for c in candidates:
        h = c.get("trait_hash") or c.get("trait_id")
        if not h:
            continue
        by_hash[str(h)] = c

    hydrated: List[Dict[str, Any]] = []
    missing: List[str] = []
    for h in cleaned:
        match = by_hash.get(h)
        if not match:
            missing.append(h)
            continue
        try:
            prevalence = float(match.get("prevalence", 0) or 0)
        except (TypeError, ValueError):
            prevalence = 0.0
        hydrated.append({
            "trait_hash":       h,
            "name":             str(match.get("name", "") or ""),
            "value":            str(match.get("value", "") or ""),
            "domain":           str(match.get("domain", "") or ""),
            "similarity_score": _SYNTHETIC_SIMILARITY_SCORE,
            "prevalence":       prevalence,
        })

    logger.info(
        "[trait_get] hydration complete requested=%d hydrated=%d missing=%d",
        len(cleaned), len(hydrated), len(missing),
    )
    return hydrated, missing


# ---------------------------------------------------------------------------
# @tool generate_icp
# ---------------------------------------------------------------------------
@tool
def generate_icp(
    audience_name: str,
    conversation_summary: str,
    trait_hashes: List[str],
    context: str = "",
    config: Annotated[RunnableConfig, InjectedToolArg] = None,
) -> str:
    """Build a new ICP (personas + clusters + analysis + market context) from a list of
    ``trait_hashes`` collected via prior ``trait_search`` calls. Use this when the user wants to
    CREATE or REGENERATE an audience profile — NOT when reading an existing one (use
    ``get_icp_info`` for that).

    HOW IT WORKS:
      • You pass a list of trait_hash strings (32 hex chars each), copied VERBATIM from earlier
        ``trait_search`` results.
      • The tool hits External's ``trait_get`` API once with the full list to validate every hash
        against the live graph and rebuild the canonical trait dicts (name, value, domain,
        prevalence) server-side. You do NOT pass full trait dicts.
      • If any hash fails validation (hallucinated / typo'd / stale), the tool returns a
        structured error listing the missing hashes. Re-run ``trait_search`` for the relevant
        dimension and rebuild your hash list — do NOT retry with mutated/guessed hashes.

    WHEN TO CALL:
      • User asks to "build an ICP", "create personas", "generate an audience", or similar.
      • You have already called ``trait_search`` multiple times across distinct signal
        dimensions (demographics, interests, behaviors, geography, brand affinities,
        purchase intent, etc.).

    BEFORE CALLING:
      1. Run ``trait_search`` multiple times with behavioral description queries, NOT keywords.
         Good: "Parents who attend youth sporting events weekly and follow youth sports leagues online"
         Bad:  "youth sports parents"
      2. Deduplicate by trait_hash. Pass EVERY hash that is plausibly relevant to the user's
         audience (supporting and secondary signals included) — there is no upper cap. Drop a
         hash only if it is clearly off-topic or trivially generic. More
         relevant signals = a sharper, richer audience.
      3. Order the hashes by importance (most-relevant first) — the pipeline preserves order.

    Args:
      audience_name: Short 2-5 word label for the audience (e.g. "Youth Soccer Parents").
      conversation_summary: 4-6 sentences covering who they are, what drives them, key behaviors,
        and why they fit the product.
      trait_hashes: List of 32-hex-char trait_hash strings, ordered most-relevant first, copied
        VERBATIM from prior ``trait_search`` results. Be inclusive — pass every hash judged
        relevant to the audience (no upper cap; the richer the input, the better the persona).
        NEVER invent or paraphrase a hash — if validation fails the entire ICP generation aborts.
      context: Everything else you've learned that didn't fit in conversation_summary —
        product specifics, pain points, competitive context, geographic nuances, etc.
    """
    # Pre-init for exception handler so the broad except can reference these
    # names safely even if the body raises before they're set.
    cfg: Dict[str, Any] = {}
    import json as _json

    try:
        cfg = config.get("configurable") or {} if config else {}
        data_source = cfg.get("data_source")  # No "zoom-info" default — fail loudly if missing
        thread_id = cfg.get("thread_id", "chat-default")

        logger.info(
            "[generate_icp] STEP 1/5 resolving data_source=%r audience=%r thread=%r hashes=%s",
            data_source, audience_name, thread_id,
            len(trait_hashes) if isinstance(trait_hashes, list) else 0,
        )

        if not data_source:
            logger.error("[generate_icp] STEP 1/5 ✗ no data_source in runtime config")
            return _json.dumps({
                "status": "error",
                "step": "1/5 resolve_data_source",
                "error": (
                    "No data_source in runtime config; cannot create ICP. "
                    "This usually means the chat session is missing workspace context."
                ),
            })

        # Resolve data_source name → integer id
        session = get_db_session()
        try:
            ds_id = get_data_source_id(session, data_source)
        finally:
            session.close()

        if not ds_id:
            logger.error(
                "[generate_icp] STEP 1/5 ✗ data_source=%r could not be resolved to an id",
                data_source,
            )
            return _json.dumps({
                "status": "error",
                "step": "1/5 resolve_data_source",
                "error": f"Unknown data_source '{data_source}'. ICP not created.",
            })

        logger.info("[generate_icp] STEP 1/5 ✓ data_source_id=%s", ds_id)

        # ── STEP 2/5: Validate + hydrate trait_hashes via trait_get ───────────
        if not isinstance(trait_hashes, list) or not trait_hashes:
            logger.error("[generate_icp] STEP 2/5 ✗ trait_hashes empty or wrong type")
            return _json.dumps({
                "status": "error",
                "step": "2/5 validate_trait_hashes",
                "error": (
                    "No trait_hashes provided. Run trait_search across multiple signal "
                    "dimensions first, then pass the resulting trait_hash strings here."
                ),
            })

        if len(trait_hashes) < 5:
            logger.error(
                "[generate_icp] STEP 2/5 ✗ only %s trait_hashes (min 5 required)",
                len(trait_hashes),
            )
            return _json.dumps({
                "status": "error",
                "step": "2/5 validate_trait_hashes",
                "error": (
                    f"Only {len(trait_hashes)} trait_hashes provided (minimum 5 required). "
                    "Run more trait_search calls and add the resulting hashes."
                ),
            })

        logger.info(
            "[generate_icp] STEP 2/5 hydrating trait_hashes count=%s",
            len(trait_hashes),
        )

        clean_traits, missing = _hydrate_traits_via_trait_get(trait_hashes)

        if missing:
            preview = missing[:5]
            ellipsis = "..." if len(missing) > 5 else ""
            logger.error(
                "[generate_icp] STEP 2/5 ✗ trait_get could not validate %d/%d hashes: %s%s",
                len(missing), len(trait_hashes), preview, ellipsis,
            )
            return _json.dumps({
                "status": "error",
                "step": "2/5 trait_get_validation",
                "error": (
                    f"{len(missing)} of {len(trait_hashes)} trait_hashes were not found in "
                    f"External's live graph. Re-run trait_search to find valid replacements; do "
                    f"NOT retry with mutated or guessed hashes. "
                    f"Missing: {preview}{ellipsis}"
                ),
                "missing_hashes": missing,
            })

        if len(clean_traits) < 5:
            logger.error(
                "[generate_icp] STEP 2/5 ✗ only %s traits hydrated (min 5 required)",
                len(clean_traits),
            )
            return _json.dumps({
                "status": "error",
                "step": "2/5 validate_trait_hashes",
                "error": (
                    f"Only {len(clean_traits)} traits could be hydrated (minimum 5 required). "
                    "Run more trait_search calls and pass more hashes."
                ),
            })

        logger.info(
            "[generate_icp] STEP 2/5 ✓ hydrated %d traits from %d hashes",
            len(clean_traits), len(trait_hashes),
        )

        # ── STEP 3/5: Import + invoke onboarding pipeline ─────────────────────
        try:
            from services.onboarding_service import run_onboarding_pipeline
        except ImportError as e:
            logger.exception("[generate_icp] STEP 3/5 ✗ import run_onboarding_pipeline failed")
            return _json.dumps({
                "status": "error",
                "step": "3/5 import_pipeline",
                "error": f"Pipeline unavailable: {e}",
            })

        logger.info(
            "[generate_icp] STEP 3/5 calling run_onboarding_pipeline audience=%r ds_id=%s thread=%r",
            audience_name, ds_id, thread_id,
        )

        try:
            result = run_onboarding_pipeline(
                audience_name=audience_name,
                conversation_str=conversation_summary,
                traits=clean_traits,
                data_source_id=ds_id,
                session_id=thread_id,
                context=context,
            )
        except Exception as pipeline_err:
            logger.exception("[generate_icp] STEP 3/5 ✗ pipeline raised exception")
            return _json.dumps({
                "status": "error",
                "step": "3/5 run_pipeline",
                "error": f"Pipeline raised: {pipeline_err}",
            })

        logger.info(
            "[generate_icp] STEP 3/5 pipeline returned type=%s keys=%s",
            type(result).__name__,
            list(result.keys()) if isinstance(result, dict) else "—",
        )

        # ── STEP 4/5: Inspect result ──────────────────────────────────────────
        if not isinstance(result, dict):
            logger.error("[generate_icp] STEP 4/5 ✗ pipeline returned non-dict")
            return _json.dumps({
                "status": "error",
                "step": "4/5 inspect_result",
                "error": "Pipeline returned an unexpected response type.",
            })

        if "error" in result:
            logger.error(
                "[generate_icp] STEP 4/5 ✗ pipeline reported error=%r",
                result.get("error"),
            )
            return _json.dumps({
                "status": "error",
                "step": "4/5 inspect_result",
                "error": result.get("error", "Pipeline failed unexpectedly."),
            })

        persona_count = len(result.get("personas", []))
        cluster_count = len(result.get("clusters", []))
        icp_template_id = result.get("icp_template_id")

        logger.info(
            "[generate_icp] STEP 4/5 ✓ icp_template_id=%s personas=%s clusters=%s audience=%r",
            icp_template_id, persona_count, cluster_count, result.get("audience_name", ""),
        )

        # ── STEP 5/5: Build response ──────────────────────────────────────────
        logger.info(
            "[generate_icp] STEP 5/5 ✓ DONE saved icp_id=%s audience=%r",
            icp_template_id, result.get("audience_name", ""),
        )

        return _json.dumps({
            "status": "success",
            "audience_name": result.get("audience_name", ""),
            "icp_template_id": icp_template_id,
            "persona_count": persona_count,
            "cluster_count": cluster_count,
            "trait_count": len(clean_traits),
            "message": (
                f"ICP generated successfully with {persona_count} personas. "
                f"Use get_icp_info with audience name '{result.get('audience_name', '')}' to view it."
            ),
        })
    except Exception as _gicp_err:
        logger.exception(
            "[generate_icp] UNCAUGHT exception audience=%r ds=%r raw_hashes=%s",
            audience_name,
            cfg.get("data_source") if isinstance(cfg, dict) else None,
            len(trait_hashes) if isinstance(trait_hashes, list) else "n/a",
        )
        return _json.dumps({
            "status": "error",
            "step": "uncaught",
            "error": f"{type(_gicp_err).__name__}: {_gicp_err}",
        })


# ---------------------------------------------------------------------------
# Export tools list — local LangChain tools (DB + custom logic)
# External MCP tools are merged at runtime — see get_all_agent_tools() below.
# ---------------------------------------------------------------------------
TOOLS: List[Callable[..., Any]] = [
    get_contact_info,
    search_customers_by_category,
    get_category_analytics,
    get_icp_info,
    remove_icp_persona_trait,
    copy_icp_persona_trait,
    get_enriched_insights,
    get_leads,
    list_available_categories,
    generate_leads,
    generate_icp,
]


# ---------------------------------------------------------------------------
# External MCP tool denylist
# ---------------------------------------------------------------------------
# These External tools are exposed by the MCP server but not useful for the
# Audience AI chat agent's ICP / lead-generation workflows. We strip them
# at runtime so the model never sees them in its tool schema (less noise →
# better tool selection accuracy on early-session turns per the GPT-5.4
# prompting guide). Override with EXTERNAL_TOOLS_DENYLIST="a,b,c" in env.
_DEFAULT_EXTERNAL_DENYLIST = {
    "group_entities_by_trait",
    "calculate_trait_lift",
    "submit_feedback",
    # The chat agent does not need to expose these to the model:
    # - entity_find: Path B of generate_leads already covers expression search
    # - generate_upload_url / generate_download_url: file-upload UX, not chat-shaped
    # - resolve_and_enrich_rows: heavy batch op, not appropriate from a chat turn
    "entity_find",
    "generate_upload_url",
    "generate_download_url",
    "resolve_and_enrich_rows",
}


def _external_tools_denylist() -> set[str]:
    raw = os.getenv("EXTERNAL_TOOLS_DENYLIST")
    if not raw:
        return set(_DEFAULT_EXTERNAL_DENYLIST)
    return {name.strip() for name in raw.split(",") if name.strip()}


# Track whether we've already logged the kept/dropped split this process so we
# don't spam logs on every chat turn.
_EXTERNAL_DENYLIST_LOGGED = False


async def get_all_agent_tools() -> List[Any]:
    """All tools bound to the chat model: local TOOLS + External MCP (best-effort).

    External MCP tools matching ``EXTERNAL_TOOLS_DENYLIST`` (env var, comma-separated)
    are filtered out. Defaults to ``group_entities_by_trait``,
    ``calculate_trait_lift``, ``submit_feedback`` — capabilities the chat
    agent is not expected to invoke.
    """
    from src.react_agent.external_mcp import get_external_tools

    global _EXTERNAL_DENYLIST_LOGGED

    external = await get_external_tools()
    denylist = _external_tools_denylist()

    kept: List[Any] = []
    dropped: List[str] = []
    for t in external:
        name = getattr(t, "name", "") or ""
        if name in denylist:
            dropped.append(name)
        else:
            kept.append(t)

    if not _EXTERNAL_DENYLIST_LOGGED:
        logger.info(
            "External tools filter | kept=%d dropped=%d denylist=%s dropped_names=%s",
            len(kept),
            len(dropped),
            sorted(denylist),
            dropped,
        )
        _EXTERNAL_DENYLIST_LOGGED = True

    return [*TOOLS, *kept]
