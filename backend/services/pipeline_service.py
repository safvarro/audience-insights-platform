"""
Pipeline Service — V2
Orchestrates the full ICP analysis pipeline using External Data V2 API.
All enrichment/resolution happens in one API call (resolve_and_enrich_rows).

Ported from test_full_pipeline_v2_end_to_end.ipynb:
  - resolve_and_enrich_rows result parsing (export.download_url)
  - generate_market_context_llm with lift_scores + enrichment_stats
  - Persona UPDATE sets all 4 fields (persona, persona_score, persona_scores, persona_list)
  - icp_analysis populated from generate_personas_from_traits result
  - persona_metrics calculated per persona
  - clusters remapped with cluster_hash from lift_scores
"""
import asyncio
import uuid
import re
import json
import logging
from datetime import datetime
from functools import partial
from io import BytesIO, StringIO
from typing import Dict, Any, Optional, List

import pandas as pd
import requests
from sqlalchemy.orm import Session

from database import Buyer
from crud import buyers, icps
from crud.data_sources import get_data_source_id_by_name
from core.config import (
    ENRICH_DOMAINS, TRAIT_DOMAINS, DOMAIN_TO_DB_COLUMN, DOMAIN_COLUMNS,
    BUYER_BATCH_SIZE, UPDATE_BATCH_SIZE,
)
from core.mcp_client import (
    generate_upload_url,
    resolve_and_enrich_rows,
    group_entities_by_trait,
    calculate_trait_lift,
)
from core.openai_client import (
    discover_columns_with_llm,
    generate_trait_insight,
    generate_market_context_llm,
    generate_personas_from_traits,
    validate_persona_hashes,
)
from core.processing import normalize_phone, normalize_category_name, safe_val
from crud.buyers import load_buyers_as_dataframe
from core.enrichment import extract_enriched_insights_from_csv
from core.stadium_distance_calculation import calculate_stadium_distances
from core.scoring import score_leads_against_personas, calculate_persona_overlap
from crud.pipeline_runs import update_progress, mark_completed

logger = logging.getLogger(__name__)


# ============================================================
# HELPERS
# ============================================================

def _parse_revenue(val):
    if val is None or str(val).strip() in ('', 'nan', 'None'):
        return None
    try:
        return int(float(str(val).replace('$', '').replace(',', '').strip()))
    except Exception:
        return None


def _parse_date(val):
    if val is None or str(val).strip() in ('', 'nan', 'None'):
        return None
    try:
        return pd.to_datetime(val).to_pydatetime()
    except Exception:
        return None


def build_buyer_record(row, data_source_id, discovered_cols, category_col) -> Dict[str, Any]:
    """Convert an enriched CSV row into a Buyer-compatible dict.
    No persona fields — those are set in the per-category scoring pass."""
    email_val = safe_val(row.get(discovered_cols.get('email', '')))
    phone_val = safe_val(row.get(discovered_cols.get('phone', '')))
    entity_id = safe_val(row.get('_entity_id'))

    rec: Dict[str, Any] = {
        'email_address': str(email_val).strip() if email_val else None,
        'mobile_phone': str(phone_val).strip() if phone_val else None,
        'person_id': str(entity_id) if entity_id else None,
        'is_resolved': entity_id is not None,
        'resolution_source': 'v2_resolve_and_enrich' if entity_id else None,
        'quality_score': safe_val(row.get('_match_score')),
        'data_source_id': data_source_id,
        'category': normalize_category_name(row.get(category_col)) if category_col else None,
        'revenue': _parse_revenue(row.get(discovered_cols.get('revenue', ''))),
        'date_purchased': _parse_date(row.get(discovered_cols.get('date_purchased', ''))),
    }

    # First/last name
    fn_col = discovered_cols.get('first_name')
    ln_col = discovered_cols.get('last_name')
    if fn_col:
        rec['first_name'] = safe_val(row.get(fn_col))
    if ln_col:
        rec['last_name'] = safe_val(row.get(ln_col))

    # Lead source
    ls_col = discovered_cols.get('lead_source')
    if ls_col:
        rec['lead_source'] = safe_val(row.get(ls_col))

    # Domain enrichment columns → Buyer DB columns
    # IMPORTANT: Parse JSON strings to dicts so JSONB columns store proper
    # JSON objects (not double-encoded strings with escaped quotes).
    for domain, db_col in DOMAIN_TO_DB_COLUMN.items():
        csv_col = f'_{domain}'
        val = row.get(csv_col)
        if pd.notna(val) and val:
            if isinstance(val, dict):
                rec[db_col] = val
            elif isinstance(val, str):
                try:
                    rec[db_col] = json.loads(val)
                except (json.JSONDecodeError, TypeError):
                    rec[db_col] = val
            else:
                rec[db_col] = val

    return rec


# ============================================================
# FULL V2 PIPELINE
# ============================================================

async def run_full_pipeline(
    db: Session,
    csv_data: pd.DataFrame,
    schema: Dict[str, Any],
    data_source: str,
    pipeline_run_id: str,
) -> Dict[str, Any]:
    """
    V2 Pipeline — all in-memory, single API call for resolve + enrich.

    Args:
        db: SQLAlchemy session
        csv_data: Pre-parsed DataFrame from the uploaded CSV
        schema: LLM-discovered column mapping (email, phone, revenue, etc.)
        data_source: Data source name (e.g. "zoom-info") — must exist in DB
        pipeline_run_id: UUID created by the route layer for progress tracking.
            The route creates a pipeline_runs row before launching this function
            as a background task. This ID is used to report progress via
            ``crud.pipeline_runs.update_progress()`` and ``mark_completed()``.

    Returns:
        dict with status, segments processed, enrichment stats, and the pipeline_run_id.

    Pipeline steps:
      GLOBAL (once):
        1. Normalize CSV (names, phones, categories, dedup)
        2. Upload CSV → generate_upload_url → PUT to S3
        3. resolve_and_enrich_rows → download enriched CSV
        4. Bulk insert buyers (batches of BUYER_BATCH_SIZE)

      PER-CATEGORY:
        5.  group_entities_by_trait → trait frequencies
        6.  calculate_trait_lift → lift scores
        7.  generate_personas_from_traits (LLM) + validate_persona_hashes
        8.  generate_market_context_llm (uses lift_scores + enrichment_stats)
        9.  score_leads_against_personas
        10. Batch UPDATE buyers with all persona fields
        11. extract_enriched_insights_from_csv (segment + per-persona)
        12. calculate_stadium_distances
        13. calculate_persona_overlap
        14. Build persona_metrics + clusters
        15. Store ICP in DB
    """
    loop = asyncio.get_event_loop()

    async def run_sync(fn, *args, **kwargs):
        return await loop.run_in_executor(None, partial(fn, *args, **kwargs))

    # Mark pipeline as in-progress now that the background task has started
    update_progress(db, pipeline_run_id, status="in_progress", current_step="Normalizing CSV", progress_pct=5.0)

    # ── Resolve data source ───────────────────────────────────────────────
    data_source_id = get_data_source_id_by_name(db, data_source)
    if not data_source_id:
        return {
            "status": "failed",
            "error": f"Data source '{data_source}' not found. Create via POST /api/admin/data-sources first.",
            "pipeline_run_id": pipeline_run_id,
        }

    df = csv_data.copy()
    logger.info(f"[pipeline] Loaded {len(df)} rows")

    # ── STEP 1: Normalize ─────────────────────────────────────────────────
    def get_schema_column(key: str):
        """Safely resolve a schema key → actual DataFrame column name (or None)."""
        col_name = schema.get(key)
        return col_name if (isinstance(col_name, str) and col_name in df.columns) else None

    email_col      = get_schema_column('email')
    phone_col      = get_schema_column('phone')
    first_name_col = get_schema_column('first_name')
    last_name_col  = get_schema_column('last_name')
    revenue_col    = get_schema_column('revenue')
    date_col       = get_schema_column('date_purchased')

    if not email_col and not phone_col:
        return {
            "status": "failed",
            "error": "No email or phone column found — identity resolution impossible.",
            "pipeline_run_id": pipeline_run_id,
        }

    # Normalize phones
    if phone_col:
        df[phone_col] = df[phone_col].apply(normalize_phone)

    # Category column
    flags = schema.get('segment_flags', [])
    if isinstance(flags, dict):
        flags = [v if isinstance(v, str) else k for k, v in flags.items()]
    flag_cols = [c for c in flags if isinstance(c, str) and c in df.columns]

    category_col = None
    if flag_cols:
        def merge_flags(row):
            active = [f for f in flag_cols
                      if str(row[f]).strip().upper() in ('TRUE', '1', 'YES', 'Y')]
            return ", ".join(active) if active else "General"
        df['_category'] = df.apply(merge_flags, axis=1)
        category_col = '_category'
    else:
        single_seg = get_schema_column('segment_single')
        if single_seg:
            df['_category'] = df[single_seg].apply(normalize_category_name)
            category_col = '_category'

    # Dedup by email + category + date + revenue (keep first)
    # Preserves legitimate multi-purchase rows (same person, different purchases)
    input_rows = len(df)
    dedup_cols = [c for c in [email_col, category_col, revenue_col, date_col] if c and c in df.columns]
    if dedup_cols:
        df = df.drop_duplicates(subset=dedup_cols, keep='first').copy()
    df = df.reset_index(drop=True)
    logger.info(f"[pipeline] After dedup: {len(df)} rows (removed {input_rows - len(df)})")

    # ── STEP 2: Upload CSV to S3 ─────────────────────────────────────────
    update_progress(db, pipeline_run_id, current_step="Uploading CSV to S3", progress_pct=10.0)
    csv_buffer = BytesIO()
    df.to_csv(csv_buffer, index=False)
    csv_bytes = csv_buffer.getvalue()

    safe_ds = re.sub(r'[^a-z0-9]+', '_', data_source.lower()).strip('_')
    filename = f"{safe_ds}_{pipeline_run_id[:8]}.csv"

    logger.info(f"[pipeline] Requesting upload URL for {filename}")
    url_result = await run_sync(
        generate_upload_url, f"ICP pipeline for {data_source}", filename
    )
    if not isinstance(url_result, dict) or 'upload_url' not in url_result:
        return {"status": "failed", "error": f"generate_upload_url failed: {url_result}", "pipeline_run_id": pipeline_run_id}

    upload_url = url_result['upload_url']
    csv_key = url_result['csv_key']
    workflow_id = url_result.get('workflow_id', str(uuid.uuid4()))
    csv_resource_uri = url_result.get('resource_uri', csv_key)

    logger.info(f"[pipeline] Uploading CSV ({len(csv_bytes):,} bytes)")
    upload_resp = await run_sync(
        requests.put, upload_url, data=csv_bytes,
        headers={'Content-Type': 'text/csv'}, timeout=120,
    )
    if upload_resp.status_code not in (200, 201):
        return {"status": "failed", "error": f"S3 upload failed: HTTP {upload_resp.status_code}", "pipeline_run_id": pipeline_run_id}

    # ── STEP 3: Resolve + Enrich ──────────────────────────────────────────
    update_progress(db, pipeline_run_id, current_step="Resolving & enriching identities", progress_pct=20.0)
    logger.info("[pipeline] Calling resolve_and_enrich_rows...")
    enrich_result = await run_sync(
        resolve_and_enrich_rows,
        csv_resource_uri, workflow_id,
        email_col=email_col or 'EMAIL',
        phone_col=phone_col or 'PHONE',
        timeout=1800,
    )

    # V2 API returns result under 'export.download_url' (notebook format)
    # Also handle legacy 'enriched_csv_url' key for backwards compatibility
    enriched_csv_url = None
    enrichment_stats = {}
    if isinstance(enrich_result, dict):
        export_block = enrich_result.get('export', {})
        if isinstance(export_block, dict) and 'download_url' in export_block:
            enriched_csv_url = export_block['download_url']
        elif 'enriched_csv_url' in enrich_result:
            enriched_csv_url = enrich_result['enriched_csv_url']
        enrichment_stats = enrich_result.get('stats', {})

    if not enriched_csv_url:
        return {"status": "failed", "error": f"resolve_and_enrich_rows failed: {enrich_result}", "pipeline_run_id": pipeline_run_id}

    logger.info(f"[pipeline] Enrichment complete — stats: {enrichment_stats}")

    # Download enriched CSV
    csv_resp = await run_sync(requests.get, enriched_csv_url, timeout=120)
    enriched_df = pd.read_csv(StringIO(csv_resp.text))
    logger.info(f"[pipeline] Enriched CSV: {len(enriched_df)} rows, {len(enriched_df.columns)} columns")

    # Validate enriched CSV has critical columns
    if '_entity_id' not in enriched_df.columns:
        logger.warning("[pipeline] Enriched CSV missing '_entity_id' column — enrichment may have failed")
    missing_domains = [f'_{d}' for d in DOMAIN_TO_DB_COLUMN if f'_{d}' not in enriched_df.columns]
    if missing_domains:
        logger.warning(f"[pipeline] Enriched CSV missing domain columns: {missing_domains[:5]}...")

    # Re-apply category normalization (column survives download)
    if category_col and category_col in df.columns and category_col not in enriched_df.columns:
        if len(enriched_df) == len(df):
            enriched_df[category_col] = df[category_col].values
    elif category_col and category_col in enriched_df.columns:
        enriched_df[category_col] = enriched_df[category_col].apply(normalize_category_name)

    # ── STEP 4: Bulk insert buyers (with dedup) ──────────────────────────
    lead_source_col = get_schema_column('lead_source')

    discovered_cols = {
        'email': email_col, 'phone': phone_col,
        'first_name': first_name_col, 'last_name': last_name_col,
        'revenue': revenue_col, 'date_purchased': date_col,
        'lead_source': lead_source_col,
    }

    # Pre-load existing buyer signatures for dedup.
    # Key: (email_address, category, date_purchased, revenue)
    # None == None in Python tuples, so null-safe by default.
    existing_rows = db.query(
        Buyer.email_address, Buyer.category, Buyer.date_purchased, Buyer.revenue
    ).filter(Buyer.data_source_id == data_source_id).all()
    existing_sigs = {(r.email_address, r.category, r.date_purchased, r.revenue) for r in existing_rows}
    logger.info(f"[pipeline] Loaded {len(existing_sigs)} existing buyer signatures for dedup")

    update_progress(db, pipeline_run_id, current_step="Inserting buyers into database", progress_pct=40.0)
    logger.info(f"[pipeline] Inserting {len(enriched_df)} buyer records (with dedup)...")
    buyer_count = 0
    skipped_count = 0
    for batch_start in range(0, len(enriched_df), BUYER_BATCH_SIZE):
        batch = enriched_df.iloc[batch_start:batch_start + BUYER_BATCH_SIZE]
        for _, row in batch.iterrows():
            rec = build_buyer_record(row, data_source_id, discovered_cols, category_col)
            sig = (rec.get('email_address'), rec.get('category'),
                   rec.get('date_purchased'), rec.get('revenue'))
            if sig in existing_sigs:
                skipped_count += 1
                continue
            existing_sigs.add(sig)  # prevent intra-batch duplicates too
            buyer = Buyer(**{k: v for k, v in rec.items() if hasattr(Buyer, k)})
            db.add(buyer)
            buyer_count += 1
        try:
            db.commit()
        except Exception as e:
            db.rollback()
            logger.error(f"[pipeline] Buyer batch insert error: {e}")
    logger.info(f"[pipeline] Inserted {buyer_count} buyers (skipped {skipped_count} duplicates)")

    # ── STEP 4.5: Load all buyers from DB as the combined dataset ─────────
    # After dedup insertion, the DB contains all unique buyers (historical + new).
    # Load them directly — no concat needed, no duplicate risk.
    combined_df = load_buyers_as_dataframe(db, data_source_id)
    if combined_df.empty:
        # Fallback: if DB load returned nothing, use enriched_df directly
        enriched_df['_source'] = 'new_enriched'
        if '_category' not in enriched_df.columns and category_col and category_col in enriched_df.columns:
            enriched_df['_category'] = enriched_df[category_col]
        combined_df = enriched_df.copy()
        logger.info(f"[pipeline] Fallback — using {len(combined_df)} enriched rows for analysis")
    else:
        logger.info(
            f"[pipeline] Loaded {len(combined_df)} total buyers from DB for analysis "
            f"({buyer_count} new + {skipped_count} re-seen + {len(combined_df) - buyer_count} historical)"
        )

    # Use '_category' as the unified category column for the combined DataFrame
    category_col = '_category'

    # ── PER-CATEGORY LOOP (Steps 5–15 from docstring) ────────────────────
    # For each segment/category, run trait analysis → personas → ICP → store.
    # See the run_full_pipeline docstring for the full step reference.
    if category_col in combined_df.columns:
        unique_categories = sorted(combined_df[category_col].dropna().unique().tolist())
    else:
        unique_categories = ['All Customers']
        combined_df['_category'] = 'All Customers'

    reports: Dict[str, Any] = {}
    warnings: List[str] = []

    for cat_idx, cat in enumerate(unique_categories):
        # Progress: 50-90% is the per-category analysis range
        cat_pct = 50.0 + (cat_idx / max(len(unique_categories), 1)) * 40.0
        update_progress(db, pipeline_run_id, current_step=f"Analyzing category: {cat} ({cat_idx+1}/{len(unique_categories)})", progress_pct=cat_pct)
        logger.info(f"[pipeline] ── Category {cat_idx+1}/{len(unique_categories)}: {cat} ──")

        df_cat = combined_df[combined_df[category_col] == cat].copy()
        if df_cat.empty:
            continue

        entity_ids = df_cat['_entity_id'].dropna().astype(str).unique().tolist()
        audience_size = len(df_cat)
        logger.info(
            f"  [{cat}] {audience_size} rows, {len(entity_ids)} resolved entities"
        )

        if len(entity_ids) < 5:
            logger.warning(f"  [{cat}] SKIPPING — too few matched entities ({len(entity_ids)})")
            reports[cat] = {"skipped": True, "reason": "too_few_entities"}
            continue

        # ── 5. Group entities by trait ────────────────────────────────────
        lift_scores = []
        cat_enrichment_stats = {}
        trait_lift_uri = None
        trait_group_workflow_id = None

        logger.info(f"  [{cat}] group_entities_by_trait...")
        trait_result = await run_sync(
            group_entities_by_trait, entity_ids, TRAIT_DOMAINS, workflow_id
        )
        if isinstance(trait_result, dict):
            cat_enrichment_stats = trait_result.get('enrichment', {})
            # Use the workflow_id echoed back by the API — it MUST match for calculate_trait_lift
            trait_group_workflow_id = trait_result.get('workflow_id', workflow_id)
            trait_lift_uri = f'workflow://{trait_group_workflow_id}/artifacts/trait_frequencies.parquet'
            logger.info(
                "  [%s] group_entities_by_trait ✓  keys=%s  enriched_entities=%s\n"
                "         pipeline_workflow_id  = %s\n"
                "         trait_group_workflow_id = %s  (match=%s)\n"
                "         trait_lift_uri          = %s",
                cat,
                list(trait_result.keys()),
                cat_enrichment_stats.get('enriched_entities', '?'),
                workflow_id,
                trait_group_workflow_id,
                workflow_id == trait_group_workflow_id,
                trait_lift_uri,
            )
        else:
            logger.warning(
                "  [%s] group_entities_by_trait returned non-dict — type=%s val=%r — "
                "trait lift + persona generation will be skipped for this category",
                cat, type(trait_result).__name__, str(trait_result),
            )

        # ── 6. Calculate trait lift ────────────────────────────────────────
        if trait_lift_uri:
            logger.info(f"  [{cat}] calculate_trait_lift...")
            lift_result = await run_sync(
                calculate_trait_lift, trait_lift_uri, trait_group_workflow_id,
                top_n=100, audience_size=cat_enrichment_stats.get('enriched_entities', len(entity_ids))
            )
            logger.info("  [%s] calculate_trait_lift full response = %s", cat, lift_result)
            if isinstance(lift_result, dict):
                lift_scores = lift_result.get('lift_scores', lift_result.get('traits', []))
                logger.info("  [%s] calculate_trait_lift -> lift_scores=%s", cat, len(lift_scores))
            else:
                logger.warning(
                    "  [%s] calculate_trait_lift returned non-dict — type=%s val=%r",
                    cat, type(lift_result).__name__ if lift_result is not None else "NoneType", str(lift_result),
                )

        # ── 7. Generate personas (LLM) + validate hashes ─────────────────
        personas = []
        icp_analysis = {}
        cat_market_context_str = f'{cat} purchases for {data_source}'

        if lift_scores:
            logger.info(f"  [{cat}] generate_personas_from_traits ({len(lift_scores)} traits)...")
            persona_result = await run_sync(
                generate_personas_from_traits, cat, lift_scores,
                market_context_str=cat_market_context_str,
                audience_size=cat_enrichment_stats.get('enriched_entities', audience_size),
            )
            logger.info(f"  [{cat}] Generated {persona_result.get('num_personas', 0)} raw personas")

            # Stage 2.5: Validate hashes — remove any LLM-hallucinated hashes
            persona_result = validate_persona_hashes(persona_result, lift_scores)
            personas = persona_result.get('personas', [])
            icp_analysis = persona_result.get('icp_analysis', {})
            logger.info(f"  [{cat}] After hash validation: {len(personas)} personas")

        # ── 8. Market context (uses lift_scores + enrichment_stats) ───────
        market_context = ''
        if personas and lift_scores:
            try:
                logger.info("  [%s] generate_market_context_llm (%s personas, %s traits)...", cat, len(personas), len(lift_scores))
                market_context = await run_sync(
                    generate_market_context_llm, cat, personas,
                    lift_scores, cat_enrichment_stats,
                )
            except Exception as mc_err:
                logger.warning(f"  [{cat}] market_context failed: {mc_err}")
                market_context = f"{cat} customers represent a key audience segment."
        else:
            market_context = f"{cat} customers represent a key audience segment."
            if not lift_scores:
                warnings.append(f"[{cat}] No lift scores — trait grouping or lift calculation may have failed")

        # ── 9. Score leads against personas ───────────────────────────────
        if personas:
            logger.info(f"  [{cat}] Scoring {len(df_cat)} leads against {len(personas)} personas...")
            df_cat = score_leads_against_personas(df_cat, personas, lift_scores)

        # ── 10. Batch UPDATE buyers with all persona fields ───────────────
        if personas and 'persona_primary' in df_cat.columns:
            logger.info(f"  [{cat}] Updating persona assignments...")
            update_count = 0
            # New enriched rows use the original CSV email column name;
            # historical rows from DB use 'email_address'. Try both.
            email_c = discovered_cols.get('email')

            for batch_start in range(0, len(df_cat), UPDATE_BATCH_SIZE):
                batch = df_cat.iloc[batch_start:batch_start + UPDATE_BATCH_SIZE]
                for _, row in batch.iterrows():
                    persona_val = row.get('persona_primary')
                    if pd.isna(persona_val):
                        continue

                    # Match buyer by email + category + data_source_id
                    # Try CSV column name first, fall back to 'email_address' (DB historical)
                    email_val = row.get(email_c) if email_c else None
                    if (not email_val or pd.isna(email_val)) and 'email_address' in row.index:
                        email_val = row.get('email_address')
                    if not email_val or pd.isna(email_val):
                        continue

                    # Parse persona scores and list from scored DataFrame
                    try:
                        scores_dict = json.loads(row.get('persona_scores_all', '{}') or '{}')
                    except (json.JSONDecodeError, TypeError):
                        scores_dict = {}
                    try:
                        list_val = json.loads(row.get('persona_all', '[]') or '[]')
                    except (json.JSONDecodeError, TypeError):
                        list_val = []

                    db.query(Buyer).filter(
                        Buyer.data_source_id == data_source_id,
                        Buyer.category == cat,
                        Buyer.email_address == email_val,
                    ).update({
                        Buyer.persona: persona_val,
                        Buyer.persona_score: safe_val(row.get('persona_primary_score')),
                        Buyer.persona_scores: scores_dict or None,
                        Buyer.persona_list: list_val or None,
                    }, synchronize_session=False)
                    update_count += 1

                try:
                    db.commit()
                except Exception as e:
                    db.rollback()
                    logger.error(f"  [{cat}] Persona update error: {e}")
            logger.info(f"  [{cat}] Updated {update_count} buyer persona assignments")

        # ── 11. Enriched insights (segment + per-persona) ─────────────────
        seg_insights = extract_enriched_insights_from_csv(df_cat, label=cat)

        persona_enriched_insights = {}
        if personas and 'persona_primary' in df_cat.columns:
            for p in personas:
                p_name = p.get('name', 'Unknown')
                p_subset = df_cat[df_cat['persona_primary'] == p_name]
                if len(p_subset) >= 5:
                    persona_enriched_insights[p_name] = extract_enriched_insights_from_csv(
                        p_subset, label=p_name
                    )
                else:
                    persona_enriched_insights[p_name] = {
                        'label': p_name, 'total_rows': len(p_subset), 'skipped': True
                    }

        # ── 12. Stadium distances ─────────────────────────────────────────
        try:
            stadium_data = calculate_stadium_distances(df_cat)
        except Exception as sd_err:
            logger.warning(f"  [{cat}] stadium distance failed: {sd_err}")
            stadium_data = {}

        # ── 13. Persona overlap ───────────────────────────────────────────
        persona_overlap = {}
        if personas and 'persona_all' in df_cat.columns:
            try:
                persona_overlap = calculate_persona_overlap(df_cat, personas)
            except Exception as po_err:
                logger.warning(f"  [{cat}] persona overlap failed: {po_err}")

        # ── 14. Cross-sell likelihood ─────────────────────────────────────
        cross_sell = {}
        if len(unique_categories) > 1:
            cat_entity_ids = set(entity_ids)
            for other_cat in unique_categories:
                if other_cat == cat:
                    continue
                other_df = combined_df[combined_df[category_col] == other_cat]
                other_ids = set(other_df['_entity_id'].dropna().astype(str).unique())
                overlap = len(cat_entity_ids & other_ids)
                if cat_entity_ids:
                    cross_sell[other_cat] = f"{overlap / len(cat_entity_ids) * 100:.1f}%"

        # ── Persona metrics (count + pct per persona) ─────────────────────
        persona_metrics = {}
        if personas and 'persona_primary' in df_cat.columns:
            for p in personas:
                p_name = p.get('name', 'Unknown')
                count = int((df_cat['persona_primary'] == p_name).sum())
                persona_metrics[p_name] = {
                    'count': count,
                    'pct': f"{(df_cat['persona_primary'] == p_name).mean() * 100:.1f}%",
                }

        # ── Clusters: remap V2 API lift_scores to API-expected format ─────
        clusters = [
            {
                'cluster_hash': s.get('trait_hash', ''),
                'name': s.get('trait_name', ''),
                'value': s.get('trait_value', ''),
                'domain': s.get('domain', ''),
                'lift': s.get('lift', 0),
                'world_prevalence': s.get('world_prevalence', 0),
                'audience_prevalence': s.get('audience_prevalence', 0),
                'under_represented': s.get('under_represented', False),
            }
            for s in (lift_scores or [])[:20]
        ]

        # ── Resolution metrics ────────────────────────────────────────────
        total_cat = len(df_cat)
        resolved_cat = int(df_cat['_entity_id'].notna().sum())
        by_method = enrichment_stats.get('by_method', {})
        resolution_metrics = {
            'total_input_rows': total_cat,
            'resolved_count': resolved_cat,
            'email_resolved': int(by_method.get('email', 0)),
            'phone_resolved': int(by_method.get('phone', 0)),
            'file_total_rows': int(enrichment_stats.get('total_rows', len(enriched_df))),
            'file_total_resolved': int(enrichment_stats.get('matched_rows', resolved_cat)),
            'enriched_count': int(cat_enrichment_stats.get('enriched_entities', 0)),
            'resolution_rate': round(resolved_cat / total_cat, 4) if total_cat else 0,
            'api_resolution_analysis': {},
        }

        # ── Build ICP data ────────────────────────────────────────────────
        icp_data = {
            "category": cat,
            "workflow_id": workflow_id,
            "csv_key": csv_key,
            "personas": personas,
            "clusters": clusters,
            "icp_analysis": icp_analysis,
            "detected_schema": schema,
            "resolution_metrics": resolution_metrics,
            "enriched_insights": seg_insights,
            "persona_enriched_insights": persona_enriched_insights,
            "persona_metrics": persona_metrics,
            "stadium_distance_data": stadium_data,
            "market_context": market_context,
            "cross_sell_likelihood": cross_sell,
            "persona_overlap": persona_overlap,
            "pipeline_run_id": pipeline_run_id,
            "data_source_id": data_source_id,
        }

        # Only save ICP when personas were actually generated.
        # Categories with 0 personas (e.g. due to too few entities, empty lift
        # scores, or LLM returning no personas) should not pollute the
        # icp_templates table — they cause 404 storms on the frontend.
        if personas:
            icps.create_icp(db, icp_data)
            db.commit()
            logger.info(f"  [{cat}] ICP saved  ({len(personas)} personas)")
            reports[cat] = {
                "personas": len(personas),
                "rows": audience_size,
                "resolved": len(entity_ids),
            }
        else:
            logger.warning(f"  [{cat}] SKIPPED ICP creation — 0 personas generated")
            reports[cat] = {
                "skipped": True,
                "reason": "no_personas_generated",
                "rows": audience_size,
                "resolved": len(entity_ids),
            }

        # ── Per-category DONE summary ─────────────────────────────────────
        logger.info(
            "  [%s] DONE ─ rows=%s resolved=%s lift_scores=%s personas=%s clusters=%s",
            cat, audience_size, len(entity_ids), len(lift_scores), len(personas), len(clusters),
        )

    # ── Final ─────────────────────────────────────────────────────────────
    skipped_cats = [c for c, r in reports.items() if r.get("skipped")]
    has_warnings = bool(warnings) or bool(skipped_cats)
    status = "partial" if has_warnings else "completed"

    if warnings:
        for w in warnings:
            logger.warning(f"[pipeline] {w}")
    logger.info(f"[pipeline] Complete — {len(reports)} categories processed (status={status})")

    # Count total personas generated across all categories
    total_personas = sum(r.get("personas", 0) for r in reports.values() if not r.get("skipped"))

    # Mark the pipeline run as complete in the pipeline_runs table
    mark_completed(
        db, pipeline_run_id,
        status="complete" if status == "completed" else "partial",
        segments_processed=len(reports),
        total_personas_generated=total_personas,
        segment_details=reports,
        enrichment_stats=enrichment_stats,
        warnings=warnings or None,
    )

    result = {
        "status": status,
        "message": f"V2 Pipeline complete! {len(reports)} category(s) processed.",
        "segments": list(reports.keys()),
        "segment_details": reports,
        "pipeline_run_id": pipeline_run_id,
        "data_source": data_source,
        "total_rows": len(enriched_df),
        "enrichment_stats": enrichment_stats,
    }
    if warnings:
        result["warnings"] = warnings
    return result
