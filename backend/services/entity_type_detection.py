"""
Persona entity-type detection and expression repair.

Decision flow (all steps are deterministic — no LLM required):

  1. CACHE      — persona["entity_type"] already set and expressions intact
                  → return immediately (cost: zero)

  2. VOTE       — tally key_traits[].domain against BUSINESS/PERSON domain sets.
                  Shared identifier domains (name, phone, address, etc.) abstain.
                  Majority wins; tie → "person" (safer default).

  3. FILTER     — if MIXED (both person + business domain traits exist), remove
                  minority-domain traits from key_traits. This is a data-quality
                  guard: well-formed personas produced by the onboarding LLM are
                  always uniform because External rejects mixed-index expressions.

  4. VALIDATE   — batch trait_get() call to confirm stored cluster_hashes still
                  exist in the detected entity_type index. All valid → WRITE-BACK.
                  Any invalid → REPAIR.

  5. REPAIR     — for EVERY invalid hash (regardless of count), find its
                  key_trait and call trait_search() with
                  (query=trait.value, entity_type=..., domains=[trait.domain])
                  to get a semantically-matched replacement hash.
                  String-replace the old hash with the new hash in the expression
                  strings — AND/OR structure is preserved exactly.
                  Traits whose hash cannot be repaired are dropped.
                  trait_search returns External-verified hashes — no hallucination.

  6. REBUILD    — last resort ONLY: triggered when expressions are completely
                  empty after all REPAIR attempts (no hashes survived).
                  Calls a lightweight LLM prompt (gpt-4.1-mini) passing
                  persona name + description + surviving key_traits (already
                  pruned to repaired/valid hashes only — no hallucination risk).

  7. WRITE-BACK — persist entity_type (and repaired/rebuilt expressions if changed)
                  back onto the persona JSONB. Uses flag_modified so SQLAlchemy
                  detects the JSONB mutation. Commits via the caller-supplied session.

Performance:
  - CACHE hit path: <1ms, zero network calls
  - VALIDATE only (all hashes valid, most personas): 1 trait_get call ~300-800ms
  - REPAIR (some stale hashes): 1 trait_get + N trait_search calls
  - REBUILD (rare, catastrophic): 1 trait_get + N trait_search + 1 LLM call
"""

import re
import json
import logging
import os
import time
from typing import Dict, List, Optional, Tuple, Any

from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from core.config import BUSINESS_TRAIT_DOMAINS, PERSON_TRAIT_DOMAINS
from core.mcp_client import trait_get, trait_search

logger = logging.getLogger(__name__)

# Regex that matches a 32-character lowercase hex hash (External cluster_hash format)
_HASH_RE = re.compile(r"\b([0-9a-f]{32})\b")

# Fraction of invalid hashes that triggers a full LLM expression rebuild
# rather than individual string-replace patching.
_REBUILD_THRESHOLD = 0.5

# ─────────────────────────────────────────────────────────────────────────────
# Pydantic schema for LLM expression rebuild output
# ─────────────────────────────────────────────────────────────────────────────
try:
    from pydantic import BaseModel, Field, ConfigDict

    class _ExpressionRebuildOutput(BaseModel):
        model_config = ConfigDict(extra="ignore")
        reach: str = Field(min_length=8)
        balanced: str = Field(min_length=8)
        precision: str = Field(min_length=8)

except ImportError:
    _ExpressionRebuildOutput = None  # type: ignore

# ─────────────────────────────────────────────────────────────────────────────
# LLM rebuild prompt
# ─────────────────────────────────────────────────────────────────────────────
_EXPRESSION_REBUILD_PROMPT = """\
You are rebuilding boolean audience-targeting expressions for a persona.

PERSONA NAME: {persona_name}
PERSONA DESCRIPTION:
{description}

VALID KEY TRAITS (these are the ONLY hashes you may use):
{key_traits_json}

TASK:
Rebuild the reach, balanced, and precision expressions using ONLY the cluster_hash
values listed above. Do NOT invent or guess hashes.

EXPRESSION RULES:
- Boolean syntax: AND / OR with parentheses only. No NOT, no other operators.
- reach    = broadest audience — fewest AND gates, most OR alternatives per group.
- balanced = moderate — more AND gates than reach, fewer OR alternatives.
- precision = tightest — most AND gates, fewest OR alternatives per group.
- Traits that define WHAT the entity IS (e.g. industry type, demographics) go in
  the first AND group (broadest gate). Traits that qualify size/scale go in the
  second group. Activity/intent signals (hiring, buying intent) go last.
- Within each AND group, alternative values for the same concept are OR'd.
  Example: "(construction_hash OR manufacturing_hash) AND (small_biz_hash OR mid_biz_hash)"

OUTPUT CONTRACT (STRICT):
Return ONLY a single JSON object. No markdown, no code fences, no commentary.
Use double quotes. No trailing commas.
{{
  "reach": "<boolean expression string>",
  "balanced": "<boolean expression string>",
  "precision": "<boolean expression string>"
}}"""


# ─────────────────────────────────────────────────────────────────────────────
# Internal helpers
# ─────────────────────────────────────────────────────────────────────────────

def _vote(key_traits: List[Dict]) -> Tuple[int, int]:
    """Count business vs person domain votes across key_traits.

    Returns (business_votes, person_votes). Shared identifier domains abstain.
    """
    bv = pv = 0
    for t in key_traits:
        d = (t.get("domain") or "").lower()
        if d in BUSINESS_TRAIT_DOMAINS:
            bv += 1
        elif d in PERSON_TRAIT_DOMAINS:
            pv += 1
    return bv, pv


def _filter_minority_traits(
    key_traits: List[Dict], entity_type: str
) -> Tuple[List[Dict], int]:
    """Remove traits belonging to the wrong entity type's domains.

    Shared identifier domains (name, phone, address, email, website, social)
    are kept regardless — they are valid for both entity types.

    Returns (surviving_traits, dropped_count).
    """
    wrong_domains = (
        PERSON_TRAIT_DOMAINS if entity_type == "business" else BUSINESS_TRAIT_DOMAINS
    )
    surviving = [t for t in key_traits if (t.get("domain") or "").lower() not in wrong_domains]
    dropped = len(key_traits) - len(surviving)
    return surviving, dropped


def _extract_expression_hashes(persona: Dict) -> List[str]:
    """Extract all unique 32-char lowercase hex hashes from any expression string."""
    expressions = persona.get("expressions") or {}
    all_text = " ".join(str(v) for v in expressions.values())
    return list(set(_HASH_RE.findall(all_text)))


def _validate_hashes_batch(
    entity_type: str, hashes: List[str]
) -> Tuple[set, set]:
    """Call trait_get in batches of ≤100 hashes.

    Returns (valid_set, invalid_set).

    Detection strategy: trait_get returns a dict with a 'trait' or 'traits'
    key for recognised hashes. Hashes that come back are valid; those absent
    from the response are invalid. A None result (transport error) is treated
    as "all unknown" — we conservatively assume all hashes need repair.
    """
    if not hashes:
        return set(), set()

    valid: set = set()
    invalid: set = set(hashes)

    for i in range(0, len(hashes), 100):
        batch = hashes[i : i + 100]
        try:
            result = trait_get(entity_type=entity_type, trait_hashes=batch, analytics_depth=5)
            if not result:
                # Transport failure — keep all as invalid (will trigger repair)
                logger.warning(
                    "[entity_type_detection] trait_get returned None for batch %d/%d",
                    i // 100 + 1,
                    (len(hashes) + 99) // 100,
                )
                continue

            if isinstance(result, dict):
                # Single-hash response: {"trait": {...}}
                trait_obj = result.get("trait")
                if isinstance(trait_obj, dict):
                    h = trait_obj.get("trait_hash")
                    if h:
                        valid.add(h)
                        invalid.discard(h)

                # Multi-hash response: {"traits": [...]}
                traits_list = result.get("traits") or []
                for t in traits_list:
                    if isinstance(t, dict):
                        h = t.get("trait_hash")
                        if h:
                            valid.add(h)
                            invalid.discard(h)

                # Error payload: indicates none of the hashes in this batch are valid
                if result.get("error"):
                    logger.warning(
                        "[entity_type_detection] trait_get error for batch: %s",
                        str(result.get("error"))[:200],
                    )
        except Exception as exc:
            logger.warning(
                "[entity_type_detection] trait_get exception for batch %d/%d: %s",
                i // 100 + 1,
                (len(hashes) + 99) // 100,
                exc,
            )

    return valid, invalid


def _repair_single_hash(trait: Dict, entity_type: str) -> Optional[str]:
    """Use trait_search to find a semantically-matched replacement for an invalid hash.

    Searches by trait["value"] (primary) with domain filter so results are
    confined to the correct domain. Falls back to trait["name"] if value is
    empty. Returns the best-match trait_hash, or None if not found.
    """
    query = (trait.get("value") or trait.get("name") or "").strip()
    domain = (trait.get("domain") or "").lower()
    if not query:
        return None

    try:
        result = trait_search(
            query=query,
            entity_type=entity_type,
            domains=[domain] if domain else None,
            limit=5,
        )
        if result and isinstance(result, dict):
            results_list = result.get("results") or []
            if results_list and isinstance(results_list[0], dict):
                fresh_hash = results_list[0].get("trait_hash")
                if fresh_hash:
                    logger.info(
                        "[entity_type_detection] repaired hash: old=%r → new=%r "
                        "(trait=%r domain=%r score=%.3f)",
                        trait.get("cluster_hash"),
                        fresh_hash,
                        query,
                        domain,
                        float(results_list[0].get("similarity_score", 0)),
                    )
                    return fresh_hash
    except Exception as exc:
        logger.warning(
            "[entity_type_detection] trait_search failed for trait=%r domain=%r: %s",
            query,
            domain,
            exc,
        )
    return None


def _patch_expressions(
    expressions: Dict[str, str], old_hash: str, new_hash: str
) -> Dict[str, str]:
    """String-replace old_hash with new_hash in all expression values.

    The AND/OR structure of the expression is preserved exactly.
    """
    return {
        k: v.replace(old_hash, new_hash) if isinstance(v, str) else v
        for k, v in expressions.items()
    }


def _drop_hash_from_expressions(
    expressions: Dict[str, str], bad_hash: str
) -> Dict[str, str]:
    """Remove an unrepairable hash from all expressions.

    Cleans up dangling ' OR ' / 'OR ' / ' OR' artifacts after removal.
    Also removes empty parentheses groups that may result.
    """
    patched: Dict[str, str] = {}
    for k, v in expressions.items():
        if not isinstance(v, str):
            patched[k] = v
            continue
        s = v
        # Replace ' OR bad_hash' or 'bad_hash OR ' patterns
        s = re.sub(r"\s*\bOR\s+" + re.escape(bad_hash) + r"\b", "", s)
        s = re.sub(r"\b" + re.escape(bad_hash) + r"\b\s+OR\s*", "", s)
        # Replace standalone hash (surrounded by parens or at expression boundaries)
        s = re.sub(r"\b" + re.escape(bad_hash) + r"\b", "", s)
        # Clean up empty parens groups like "( )" or "()"
        s = re.sub(r"\(\s*\)", "", s)
        # Collapse multiple whitespace
        s = re.sub(r"\s{2,}", " ", s).strip()
        # Remove leading/trailing AND operators
        s = re.sub(r"^\s*AND\s+", "", s)
        s = re.sub(r"\s+AND\s*$", "", s)
        patched[k] = s
    return patched


def _llm_rebuild_expressions(
    persona: Dict, key_traits: List[Dict]
) -> Optional[Dict[str, str]]:
    """Call gpt-4.1-mini to rebuild reach/balanced/precision from surviving key_traits.

    Only called when hash repair alone is insufficient (≥50% invalid hashes
    or significant trait count changed after domain filtering).

    Returns {"reach": "...", "balanced": "...", "precision": "..."} or None.
    """
    try:
        from openai import OpenAI
        import json as _json

        oai_client = OpenAI(api_key=os.getenv("OPENAI_API_KEY", ""))
        model = os.getenv("OPENAI_FALLBACK_MODEL_ONBOARDING", "gpt-4.1-mini")

        traits_for_prompt = [
            {
                "cluster_hash": t.get("cluster_hash", ""),
                "name": t.get("name", ""),
                "value": t.get("value", ""),
                "domain": t.get("domain", ""),
                "lift": t.get("lift", 0),
                "insight": t.get("insight", ""),
            }
            for t in key_traits
            if t.get("cluster_hash")
        ]

        if not traits_for_prompt:
            logger.error("[entity_type_detection] LLM rebuild: no valid traits to pass")
            return None

        prompt = _EXPRESSION_REBUILD_PROMPT.format(
            persona_name=persona.get("name", "Unknown"),
            description=persona.get("description", ""),
            key_traits_json=_json.dumps(traits_for_prompt, indent=1),
        )

        t0 = time.monotonic()
        response = oai_client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"},
            temperature=0.0,
            max_tokens=2048,
        )
        dt = time.monotonic() - t0
        raw = (response.choices[0].message.content or "").strip()
        logger.info(
            "[entity_type_detection] LLM rebuild: model=%s dt=%.1fs out_chars=%s",
            model, dt, len(raw),
        )

        if not raw:
            logger.error("[entity_type_detection] LLM rebuild: empty response")
            return None

        data = _json.loads(raw)
        if _ExpressionRebuildOutput:
            validated = _ExpressionRebuildOutput.model_validate(data)
            return validated.model_dump()
        # Fallback if pydantic not available
        if all(k in data for k in ("reach", "balanced", "precision")):
            return {k: data[k] for k in ("reach", "balanced", "precision")}
        logger.error("[entity_type_detection] LLM rebuild: missing required keys: %s", list(data.keys()))
        return None

    except Exception as exc:
        logger.error("[entity_type_detection] LLM rebuild failed: %s", exc)
        return None


# ─────────────────────────────────────────────────────────────────────────────
# Public API
# ─────────────────────────────────────────────────────────────────────────────

def classify_persona_entity_type(
    persona: Dict,
    icp: Any,               # ICPTemplate ORM object (for flag_modified)
    db: Session,
    *,
    force_revalidate: bool = False,
) -> str:
    """Detect entity_type for a persona and repair stale/invalid expressions.

    Returns 'person' or 'business'. Caches the result on persona["entity_type"]
    so subsequent calls are free (cache hit → immediate return).

    Args:
        persona:          The persona dict from icp.personas[] (mutated in-place).
        icp:              ICPTemplate ORM object (flag_modified is called on it).
        db:               SQLAlchemy session used for committing the write-back.
        force_revalidate: Skip cache and re-run the full detection pipeline.
                          Useful for debugging or after bulk trait migrations.

    Logs a structured dict at INFO for every call under the prefix:
        [/new_leads] STEP 2b entity_type_detection
    """
    persona_name = persona.get("name", "<unnamed>")

    # ── STEP 1: CACHE ────────────────────────────────────────────────────────
    cached_et = persona.get("entity_type")
    has_expressions = bool(
        persona.get("expressions") and any(persona["expressions"].values())
    )
    if cached_et and has_expressions and not force_revalidate:
        logger.info(
            "[entity_type_detection] cache hit: persona=%r entity_type=%s",
            persona_name, cached_et,
        )
        return cached_et

    detection_log: Dict[str, Any] = {
        "persona": persona_name,
        "cached": cached_et,
        "force_revalidate": force_revalidate,
    }
    modified = False  # track whether we need to write back

    # ── STEP 2: DOMAIN VOTE ──────────────────────────────────────────────────
    key_traits: List[Dict] = persona.get("key_traits") or []
    bv, pv = _vote(key_traits)
    detection_log["business_votes"] = bv
    detection_log["person_votes"] = pv
    detection_log["sample_domains"] = list({
        (t.get("domain") or "").lower() for t in key_traits[:10]
    })

    if bv > 0 and pv == 0:
        entity_type = "business"
    elif pv > 0 and bv == 0:
        entity_type = "person"
    elif bv > pv:
        entity_type = "business"
    else:
        entity_type = "person"   # tie or all-shared → safe default

    detection_log["vote_result"] = entity_type

    # ── STEP 3: FILTER MINORITY TRAITS (only on mixed) ───────────────────────
    is_mixed = bv > 0 and pv > 0
    if is_mixed:
        surviving_traits, dropped_count = _filter_minority_traits(key_traits, entity_type)
        if dropped_count:
            logger.warning(
                "[entity_type_detection] MIXED domains: dropped %d minority traits "
                "from persona=%r (keeping entity_type=%s)",
                dropped_count, persona_name, entity_type,
            )
            persona["key_traits"] = surviving_traits
            key_traits = surviving_traits
            modified = True
            detection_log["minority_traits_dropped"] = dropped_count

    # ── STEP 4: HASH VALIDATION ──────────────────────────────────────────────
    expression_hashes = _extract_expression_hashes(persona)
    total_hashes = len(expression_hashes)
    needs_rebuild = False

    if not expression_hashes:
        # No expressions at all — need a full rebuild
        logger.info(
            "[entity_type_detection] no expressions found for persona=%r — will rebuild",
            persona_name,
        )
        needs_rebuild = True
        modified = True
        detection_log["validation"] = "no_expressions"
    else:
        valid_set, invalid_set = _validate_hashes_batch(entity_type, expression_hashes)
        detection_log["validation"] = {
            "total": total_hashes,
            "valid": len(valid_set),
            "invalid": len(invalid_set),
        }
        logger.info(
            "[entity_type_detection] hash validation: persona=%r total=%d valid=%d invalid=%d",
            persona_name, total_hashes, len(valid_set), len(invalid_set),
        )

        if invalid_set:
            # ── STEP 5: PATCH INDIVIDUAL HASHES ──────────────────────────────
            # Always attempt trait_search repair for EVERY invalid hash
            # regardless of how many are invalid.  trait_search returns
            # External-verified hashes — it cannot hallucinate.
            # LLM rebuild is deferred until AFTER all repair attempts and only
            # fires if expressions are completely empty afterwards.
            invalid_ratio = len(invalid_set) / max(total_hashes, 1)
            logger.info(
                "[entity_type_detection] %.0f%% hashes invalid for persona=%r "
                "— attempting trait_search repair for all %d invalid hashes",
                invalid_ratio * 100, persona_name, len(invalid_set),
            )
            detection_log["repair_strategy"] = "hash_patch"
            detection_log["repairs"] = []

            # Build hash → key_trait lookup
            hash_to_trait: Dict[str, Dict] = {
                t.get("cluster_hash"): t
                for t in key_traits
                if t.get("cluster_hash")
            }

            expressions: Dict[str, str] = dict(persona.get("expressions") or {})

            for bad_hash in invalid_set:
                trait = hash_to_trait.get(bad_hash)
                if not trait:
                    # Hash in expression but not in key_traits — just remove it
                    logger.warning(
                        "[entity_type_detection] hash %r is in expression but "
                        "not in key_traits — dropping from expressions",
                        bad_hash,
                    )
                    expressions = _drop_hash_from_expressions(expressions, bad_hash)
                    modified = True
                    detection_log["repairs"].append(
                        {"bad_hash": bad_hash, "action": "dropped_no_trait"}
                    )
                    continue

                fresh_hash = _repair_single_hash(trait, entity_type)
                if fresh_hash:
                    # Update cluster_hash in the key_trait entry
                    trait["cluster_hash"] = fresh_hash
                    # Patch all expression strings
                    expressions = _patch_expressions(expressions, bad_hash, fresh_hash)
                    modified = True
                    detection_log["repairs"].append(
                        {"bad_hash": bad_hash, "new_hash": fresh_hash,
                         "trait": trait.get("name")}
                    )
                else:
                    # Cannot repair — drop from key_traits and expressions
                    logger.warning(
                        "[entity_type_detection] cannot repair hash %r for "
                        "trait=%r — dropping",
                        bad_hash, trait.get("name"),
                    )
                    persona["key_traits"] = [
                        t for t in persona.get("key_traits", [])
                        if t.get("cluster_hash") != bad_hash
                    ]
                    key_traits = persona["key_traits"]
                    expressions = _drop_hash_from_expressions(expressions, bad_hash)
                    modified = True
                    detection_log["repairs"].append(
                        {"bad_hash": bad_hash, "action": "dropped_no_repair",
                         "trait": trait.get("name")}
                    )

            persona["expressions"] = expressions

            # LLM rebuild as last resort — only when ALL hashes were removed
            # (expressions completely empty) AND there are still surviving traits
            # to pass.  key_traits is already pruned to valid/repaired traits only.
            remaining_hashes = _extract_expression_hashes(persona)
            if not remaining_hashes and key_traits:
                needs_rebuild = True
                modified = True
                detection_log["repair_strategy"] = "llm_rebuild_all_dropped"
                logger.warning(
                    "[entity_type_detection] all expression hashes removed after "
                    "repair for persona=%r — falling back to LLM rebuild with "
                    "%d surviving traits",
                    persona_name, len(key_traits),
                )

    # ── STEP 6: REBUILD EXPRESSIONS (if needed) ──────────────────────────────
    if needs_rebuild:
        logger.info(
            "[entity_type_detection] rebuilding expressions for persona=%r via LLM",
            persona_name,
        )
        new_expressions = _llm_rebuild_expressions(persona, key_traits)
        if new_expressions:
            persona["expressions"] = new_expressions
            detection_log["expressions_rebuilt"] = True
            logger.info(
                "[entity_type_detection] expressions rebuilt OK for persona=%r",
                persona_name,
            )
        else:
            detection_log["expressions_rebuilt"] = False
            logger.error(
                "[entity_type_detection] expression rebuild failed for persona=%r — "
                "leaving expressions as-is",
                persona_name,
            )

    # ── STEP 7: WRITE-BACK ───────────────────────────────────────────────────
    persona["entity_type"] = entity_type
    detection_log["entity_type"] = entity_type
    detection_log["modified"] = modified

    if modified or not cached_et:
        try:
            flag_modified(icp, "personas")
            db.commit()
            logger.info(
                "[entity_type_detection] write-back OK: persona=%r entity_type=%s modified=%s",
                persona_name, entity_type, modified,
            )
        except Exception as exc:
            db.rollback()
            logger.error(
                "[entity_type_detection] write-back FAILED for persona=%r: %s",
                persona_name, exc,
            )

    logger.info("[entity_type_detection] result: %s", detection_log)
    return entity_type
