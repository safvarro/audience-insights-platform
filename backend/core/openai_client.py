"""
OpenAI Client Functions — V2
Handles LLM-based operations for the ICP platform.

Ported from watt_data_pipeline_detailed_v2.ipynb / test_full_pipeline_v2_end_to_end.ipynb:
  - extract_icp_signals (flat: top_distinctive_traits + exclusion_signals, uses API trait_hash)
  - organize_traits_for_prompt (domain-grouped, ANCHOR/STRONG/SUPPORTING tiers, mutually exclusive)
  - generate_personas_from_traits (detailed 120-line prompt with distribution/balance/quality rules)
  - validate_persona_hashes (API trait_hash based, expression cleaning)
  - generate_market_context_llm (uses lift_scores + enrichment_stats)
"""
import os
import json
import time
import logging
import pandas as pd
from collections import defaultdict
from typing import Dict, Any, List, Optional
from openai import OpenAI

from core.config import LLM_BULLET_LIST_FORMATTING

logger = logging.getLogger(__name__)

# Model defaults (env-overridable to prevent accidental drift)
OPENAI_MODEL_DISCOVER_COLUMNS = os.getenv("OPENAI_MODEL_DISCOVER_COLUMNS", "gpt-4.1-mini")
OPENAI_MODEL_MARKET_CONTEXT = os.getenv("OPENAI_MODEL_MARKET_CONTEXT", "gpt-4.1-mini")
OPENAI_MODEL_TRAIT_INSIGHT = os.getenv("OPENAI_MODEL_TRAIT_INSIGHT", "gpt-4.1-mini")
OPENAI_MODEL_PERSONA_GEN = os.getenv("OPENAI_MODEL_PERSONA_GEN", "gpt-5.4")

# Initialize OpenAI client
openai_client = None
try:
    openai_client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
except Exception as e:
    print(f"Failed to initialize OpenAI client: {e}")


# ═══════════════════════════════════════════════════════
# Schema Discovery
# ═══════════════════════════════════════════════════════

def discover_columns_with_llm(df: pd.DataFrame) -> Dict[str, Any]:
    """Use LLM to discover and map CSV columns to standardized fields.

    Args:
        df: DataFrame to analyze

    Returns:
        Dictionary mapping standard field names to column names
    """
    sample_json = df.head(100).to_json(orient='records')

    prompt = f"""I have a dataset with the following columns:
{df.columns.tolist()}

Sample data from the first 100 rows:
{sample_json}

Your task is to map these dataset headers to the following standardized internal fields.
Return a JSON object with these EXACT keys:

- "email": The header for email addresses.
- "phone": The header for phone numbers.
- "company": The header for a BUSINESS or ORGANIZATION name only (e.g. 'Company', 'Organization', 'Business Name', 'Employer'). NEVER map person name columns like 'OWNER NAME', 'owner', 'first name', or 'last name' here. Return null if no true company column exists.
- "first_name": The header for first name only (if a separate column exists), else null.
- "last_name": The header for last name only (if a separate column exists), else null.
- "full_name": The header for a combined full name column (if one exists), else null.
- "owner_name": The header for an owner or account holder name column (e.g. 'OWNER NAME', 'owner', 'account_name'). Only populate this when first_name/last_name/full_name are all unavailable, else null.
- "segment_single": The SINGLE header that contains customer categories or ticket types (e.g., 'Season', 'Single Game', 'Suite').
  Look for: 'ticket_type_category', 'category', 'segment', 'Ticket type category', or 'PURCHASE TYPE'.
- "segment_flags": A LIST of headers that act as boolean toggles (Yes/No, 1/0) for specific customer groups.
  WARNING: DO NOT include technical or payment flags like 'paid', 'comp', 'renewal_ind', 'printed', 'flex_plan_purchase', or 'privacy_opt_out'.
- "revenue": The header for revenue, price, amount paid, ticket price, or purchase amount. Return null if no such column exists.
- "date_purchased": The header for purchase date, transaction date, or date of purchase. Return null if no such column exists.
- "lead_source": The header for lead source, acquisition source, referral source, marketing source, or how the lead/buyer was acquired. IMPORTANT: Almost any column with "source" in the name is likely the lead source. Return null if no such column exists.

CRITICAL RULES:
1. Every value you return MUST be a character-for-character match of a column name in the provided 'Dataset Columns' list.
2. Do NOT use data values (like names or specific category values) as column headers.
3. If no matching header exists for a field, return null (or an empty list for segment_flags).
4. Name priority: first_name+last_name > full_name > owner_name. NEVER put a person name into company.
"""

    try:
        if not openai_client:
            return {}

        response = openai_client.chat.completions.create(
            model=OPENAI_MODEL_DISCOVER_COLUMNS,
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"},
            temperature=0,
            top_p=1,
        )
        return json.loads(response.choices[0].message.content)
    except Exception as e:
        print(f"LLM Discovery Error: {e}")
        return {}


# ═══════════════════════════════════════════════════════
# Market Context Generation
# ═══════════════════════════════════════════════════════

def generate_market_context_llm(
    segment_name: str,
    personas: List[Dict],
    lift_scores: List[Dict],
    enrichment_stats: Dict,
) -> str:
    """Generate a 2-3 sentence market context summary.

    Ported from V2 notebook: uses top lift traits and enrichment stats
    instead of enriched demographic insights.

    Args:
        segment_name: Name of the customer segment
        personas: List of persona dictionaries
        lift_scores: Lift score list from calculate_trait_lift
        enrichment_stats: Stats dict from group_entities_by_trait

    Returns:
        Plain-text market context description
    """
    if not openai_client:
        return f"{segment_name} customers represent a key audience segment."

    total = enrichment_stats.get('enriched_entities', 0)
    persona_names = [p.get('name', '') for p in (personas or []) if p.get('name')]

    top_traits = sorted(
        [s for s in lift_scores if not s.get('under_represented', False)],
        key=lambda x: x.get('lift', 0),
        reverse=True,
    )[:3]

    trait_highlights = ', '.join(
        [f"{t.get('trait_name', '')} ({t.get('lift', 0):.1f}x)" for t in top_traits]
    )

    prompt = f"""Write a 2-3 sentence market context for "{segment_name}".
Facts:
- Total profiles: {total:,}
- Top traits: {trait_highlights}
- Personas: {', '.join(persona_names) if persona_names else 'N/A'}
Be factual and professional. Plain text only.

{LLM_BULLET_LIST_FORMATTING}"""

    try:
        response = openai_client.chat.completions.create(
            model=OPENAI_MODEL_MARKET_CONTEXT,
            messages=[{'role': 'user', 'content': prompt}],
            max_tokens=200,
            temperature=0,
            top_p=1,
        )
        return response.choices[0].message.content.strip()
    except Exception:
        return f'{segment_name} customers represent a key audience segment.'


# ═══════════════════════════════════════════════════════
# Trait Insight Generation
# ═══════════════════════════════════════════════════════

def generate_trait_insight(trait: Dict) -> str:
    """Generate a human-readable insight for a cluster/trait.

    Args:
        trait: Trait dictionary with name, value, lift, etc.

    Returns:
        Single-sentence insight explaining business meaning
    """
    name = trait.get('name', trait.get('trait_name', '')).replace('_', ' ').title()
    value = trait.get('value', trait.get('trait_value', ''))
    lift = trait.get('lift', 1.0)
    under_rep = trait.get('under_represented', False)

    fallback_insight = (
        f"Under-represented in {name} ({value}), suggesting limited alignment with this demographic characteristic."
        if under_rep else
        f"Over-represented in {name} ({value}), indicating strong affinity with this audience segment."
    )

    if not openai_client:
        return fallback_insight

    try:
        domain = trait.get('domain', '')
        audience_prev = trait.get('audience_prevalence', 0)
        world_prev = trait.get('world_prevalence', 0)

        aud_pct = f"{audience_prev * 100:.1f}%" if audience_prev else "N/A"
        world_pct = f"{world_prev * 100:.1f}%" if world_prev else "N/A"

        direction = "under-represented" if under_rep else "over-represented"

        prompt = f"""Generate a single business insight sentence for this customer trait:

Attribute: {name}
Value: {value}
Domain: {domain}
Lift: {lift:.2f}x ({"under" if under_rep else "over"}-represented)
Audience: {aud_pct}
General Population: {world_pct}

Write ONE sentence that:
1. States whether this trait is {direction}
2. Explains what this means for the business (marketing, targeting, messaging)
3. Suggests an opportunity or implication

Output only the insight sentence, no preamble or explanation.

{LLM_BULLET_LIST_FORMATTING}"""

        response = openai_client.chat.completions.create(
            model=OPENAI_MODEL_TRAIT_INSIGHT,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=100,
            temperature=0,
            top_p=1,
        )
        return response.choices[0].message.content.strip()

    except Exception as e:
        print(f"Trait insight generation failed for '{name}' ({value}): {str(e)}")
        return fallback_insight


# ═══════════════════════════════════════════════════════
# V2 Persona Generation Pipeline
# Ported from test_full_pipeline_v2_end_to_end.ipynb
# ═══════════════════════════════════════════════════════

def extract_icp_signals(
    lift_scores: List[Dict],
    *,
    top_n: int = 100,
    exclusion_n: int = 100,
    over_min_lift: float = 1.8,
    under_max_lift: float = 0.55,
    min_audience_prevalence: float = 0.005,
) -> Dict[str, Any]:
    """Stage 1 (rule-based): Extract top distinctive traits and exclusion signals.

    Uses API-provided trait_hash directly (NOT computed MD5).

    Args:
        lift_scores: Raw lift scores from calculate_trait_lift API
        top_n: Max over-represented traits to return
        exclusion_n: Max under-represented traits to return
        over_min_lift: Minimum lift for over-represented (default 1.8)
        under_max_lift: Maximum lift for under-represented (default 0.55)
        min_audience_prevalence: Minimum audience prevalence to include

    Returns:
        Dict with top_distinctive_traits and exclusion_signals lists
    """
    top_distinctive_traits = []
    exclusion_signals = []

    for t in lift_scores:
        lift = t.get('lift', 0)
        prevalence = t.get('audience_prevalence', 0)

        if prevalence < min_audience_prevalence:
            continue

        if lift >= over_min_lift:
            top_distinctive_traits.append({
                'cluster_hash': t.get('trait_hash', ''),
                'domain': t.get('domain', ''),
                'name': t.get('trait_name', ''),
                'value': t.get('trait_value', ''),
                'audience_percent': prevalence,
                'world_percent': t.get('world_prevalence', 0),
                'lift': lift,
            })
        elif lift <= under_max_lift:
            exclusion_signals.append({
                'cluster_hash': t.get('trait_hash', ''),
                'domain': t.get('domain', ''),
                'name': t.get('trait_name', ''),
                'value': t.get('trait_value', ''),
                'inverse_lift': lift,
            })

    top_distinctive_traits.sort(key=lambda x: x['lift'], reverse=True)
    exclusion_signals.sort(key=lambda x: x['inverse_lift'])

    return {
        'top_distinctive_traits': top_distinctive_traits[:top_n],
        'exclusion_signals': exclusion_signals[:exclusion_n],
    }


def organize_traits_for_prompt(
    icp_signals: Dict,
    segment_name: str,
    market_context_str: str,
    audience_size: int,
) -> Dict[str, Any]:
    """Organize ICP signals into domain-grouped, tiered format for LLM prompt.

    Creates 3 tiers:
      - ANCHOR (lift >= 5.0x) — strongest signals
      - STRONG (lift 2.5-5.0x)
      - SUPPORTING (lift 1.8-2.5x)

    Also detects mutually exclusive traits (same domain+name, different values).

    Returns:
        Dict with formatted_prompt_section, domain_groups, tiers, mutually_exclusive
    """
    over = icp_signals['top_distinctive_traits']
    under = icp_signals['exclusion_signals']

    # Group by domain
    domain_groups = {}
    for t in over:
        d = t['domain']
        domain_groups.setdefault(d, []).append(t)

    # Tier classification
    tiers = {'anchor': [], 'strong': [], 'supporting': []}
    for t in over:
        if t['lift'] >= 5.0:
            tiers['anchor'].append(t)
        elif t['lift'] >= 2.5:
            tiers['strong'].append(t)
        else:
            tiers['supporting'].append(t)

    # Detect mutually exclusive traits
    name_values = defaultdict(list)
    for t in over:
        name_values[(t['domain'], t['name'])].append(t['value'])

    mutually_exclusive = [
        {'name': n, 'domain': d, 'values': v}
        for (d, n), v in name_values.items()
        if len(v) > 1
    ]

    # Build formatted prompt section
    lines = [
        'AUDIENCE CONTEXT:',
        f'  Segment: "{segment_name}"',
        f'  Description: {market_context_str}',
        f'  Enriched profiles: {audience_size:,}',
        '',
        'TRAIT IMPORTANCE TIERS:',
        f'  ANCHOR (lift >= 5.0x): {len(tiers["anchor"])} traits',
        f'  STRONG (lift 2.5-5.0x): {len(tiers["strong"])} traits',
        f'  SUPPORTING (lift 1.8-2.5x): {len(tiers["supporting"])} traits',
        '',
        'OVER-REPRESENTED TRAITS BY DOMAIN:',
    ]

    for domain in sorted(domain_groups.keys()):
        traits = sorted(domain_groups[domain], key=lambda x: x['lift'], reverse=True)
        lines.append(f'\n  -- {domain.upper()} ({len(traits)} traits) --')

        for t in traits:
            tier = 'ANCHOR' if t['lift'] >= 5.0 else ('STRONG' if t['lift'] >= 2.5 else 'SUPPORT')
            lines.append(
                f'  [{tier}] {t["name"]} = {t["value"]} '
                f'(lift: {t["lift"]:.2f}x, aud: {t["audience_percent"]:.1%}, hash: {t["cluster_hash"]})'
            )

    lines.append('')

    if mutually_exclusive:
        lines.append('MUTUALLY EXCLUSIVE TRAITS (same person can only have ONE value):')
        for me in mutually_exclusive:
            lines.append(f'  - {me["domain"]}.{me["name"]}: {me["values"]}')
        lines.append('')

    lines.append('UNDER-REPRESENTED TRAITS (use as AND NOT exclusions):')
    for t in under[:20]:
        lines.append(
            f'  - {t["name"]} = {t["value"]} '
            f'(domain: {t["domain"]}, inverse_lift: {t["inverse_lift"]:.2f}x, hash: {t["cluster_hash"]})'
        )

    return {
        'formatted_prompt_section': '\n'.join(lines),
        'domain_groups': domain_groups,
        'tiers': tiers,
        'mutually_exclusive': mutually_exclusive,
    }


def generate_personas_from_traits(
    segment_name: str,
    lift_scores: List[Dict],
    market_context_str: str = '',
    audience_size: int = 0,
) -> Dict[str, Any]:
    """Stage 2 (LLM): Generate personas using organized, tiered trait data.

    Ported from watt_data_pipeline_detailed_v2.ipynb / test_full_pipeline_v2_end_to_end.ipynb.
    Uses the full detailed prompt with distribution rules, balance rules, and quality checks.

    Args:
        segment_name: Category / segment name
        lift_scores: Raw lift scores from API
        market_context_str: Market context description
        audience_size: Number of enriched profiles

    Returns:
        Dict with num_personas, reasoning, personas, icp_analysis
    """
    if not openai_client:
        return {'num_personas': 0, 'personas': [], 'icp_analysis': {}, 'error': 'OpenAI client not available'}

    icp_signals = extract_icp_signals(lift_scores)
    organized = organize_traits_for_prompt(icp_signals, segment_name, market_context_str, audience_size)
    trait_section = organized['formatted_prompt_section']

    n_anchor = len(organized['tiers']['anchor'])
    n_strong = len(organized['tiers']['strong'])
    n_support = len(organized['tiers']['supporting'])
    n_total = n_anchor + n_strong + n_support
    n_domains = len(organized['domain_groups'])

    me_warning = ''
    if organized['mutually_exclusive']:
        me_lines = ['MUTUALLY EXCLUSIVE TRAITS — a person can only have ONE value:']
        for me in organized['mutually_exclusive']:
            me_lines.append(f"  - {me['domain']}.{me['name']}: {me['values']}")
        me_lines.append('RULE: Never put multiple values of the same trait_name in one persona.')
        me_warning = '\n'.join(me_lines)

    # Full V2 prompt — uses .format() for safe interpolation (no f-string brace issues)
    prompt = """
You are a senior marketing data analyst building customer personas.

{trait_section}

━━━ TASK 1: DETERMINE PERSONA COUNT ━━━
There are {n_total} traits across {n_domains} domains.
- {n_anchor} ANCHOR traits (lift >= 5x) — strongest signals
- {n_strong} STRONG traits (lift 2.5-5x)
- {n_support} SUPPORTING traits (lift 1.8-2.5x)

Consider these differentiation axes:
  1. PRIMARY MOTIVATION: Why attend? (family, sports passion, social, entertainment)
  2. LIFECYCLE STAGE: Young singles, families with kids, empty nesters
  3. SPENDING PROFILE: Budget-conscious vs affluent
  4. ENGAGEMENT DEPTH: Casual vs potential repeat buyer
  5. INTEREST PROFILE: Sports-focused vs general entertainment

Create enough personas to cover ALL over-represented traits.
Traits CAN overlap between personas where natural, but personas must remain distinct.

{me_warning}

━━━ TASK 2: PLAN TRAIT DISTRIBUTION BEFORE WRITING PERSONAS ━━━
Before generating personas, FIRST mentally assign traits across personas.

DISTRIBUTION RULES (CRITICAL):
1. Distribute ANCHOR and STRONG traits as EVENLY as possible across personas. 
2. DO NOT place most or all highest-lift traits into a single persona.
3. Each persona should feel similarly "strong" in differentiation power and should represent a different audience.
4. Each persona should receive:
   - at least 1 ANCHOR trait if enough anchors exist or multiple STRONG traits
5. SUPPORTING traits should be used to round out and humanize each persona.
6. If a trait clearly fits multiple personas, reuse is allowed — but avoid excessive repetition.
7. Build personas from CLUSTERS of naturally compatible traits, not from leftovers.
8. Do NOT create a weak "miscellaneous" persona that only receives leftover traits.
9. Divide all the over represented traits across personas

━━━ TASK 3: BUILD THE PERSONAS ━━━
Every ANCHOR and STRONG trait MUST appear in at least one persona.
SUPPORTING traits should be assigned where they naturally fit.

TRAIT BALANCE RULE (CRITICAL):
Each persona MUST have a MIX of trait prevalence levels:
  - At least 1-2 RARE traits (audience prevalence < 5%) — these are differentiators
  - At least 1-2 COMMON traits (audience prevalence > 15%) — these give scoring reach
  - Do NOT create personas with ONLY rare traits (they will match nobody)
  - Do NOT create personas with ONLY common traits (they won't differentiate)

LIFT BALANCE RULE (VERY IMPORTANT):
Each persona should have a BALANCED lift profile:
  - Include at least 1 high-lift differentiator
  - Include at least 1 mid-lift trait for stability
  - Avoid personas composed only of the very highest-lift traits
  - Avoid personas composed only of weaker supporting traits
  - Personas should be relatively balanced in overall trait strength

UNIQUENESS RULE:
Each persona should have at least 2 trait names NOT shared with any other persona.


COHERENCE RULE:
Each persona must feel like a REAL audience segment with:
  - a clear motivation
  - a believable lifestyle pattern
  - a commercially useful targeting angle

COMPLETE COVERAGE RULE (MOST IMPORTANT):
Every over-represented trait listed above MUST appear as a key_trait in at least one persona.
No trait should be left unassigned. Distribute ALL traits across personas.

QUALITY CHECK BEFORE FINALIZING:
Before outputting final JSON, internally verify:
1. Are ALL over-represented traits assigned to at least one persona? If not, fix this first.
2. Are top-lift traits spread across personas instead of concentrated?
3. Does every persona have at least one genuinely differentiating trait?
4. Does every persona feel commercially usable and distinct?
5. Is any persona noticeably weaker than the others? If yes, rebalance.

━━━ OUTPUT FORMAT (JSON only, no markdown) ━━━
{{
  "num_personas": <integer>,
  "reasoning": "2-3 sentences on differentiation axes.",
  "personas": [
    {{
      "name": "Memorable name",
      "description": "3-4 sentences: who they are, motivation, lifestyle.",
      "key_traits": [
        {{
          "cluster_hash": "<COPY EXACT hash from input>",
          "domain": "<copy>",
          "name": "<copy trait name>",
          "value": "<copy trait value>",
          "lift": <copy numeric lift>,
          "insight": "1 sentence: what this trait reveals about THIS persona"
        }}
      ],
      "expressions": {{
        "precision": "<hash1> AND <hash2>",
        "balanced": "<hash1> OR <hash2> AND NOT <exclusion_hash>",
        "reach": "<hash1> OR <hash2> OR <hash3> OR <hash4>"
      }}
    }}
  ],
  "icp_analysis": {{
    "summary": "4-5 sentences synthesizing all personas."
  }}
}}

CRITICAL RULES:
1. Copy trait_hash CHARACTER-FOR-CHARACTER. Never invent hashes.
2. Each persona must be MEANINGFULLY DISTINCT.
3. Boolean expressions use ONLY hashes from input.
4. NEVER put multiple values of same trait_name in one persona.
5. Valid JSON only — no markdown, no backticks.
""".format(
        trait_section=trait_section,
        n_total=n_total,
        n_domains=n_domains,
        n_anchor=n_anchor,
        n_strong=n_strong,
        n_support=n_support,
        me_warning=me_warning,
    )

    # ── Retry loop: up to 3 attempts for API errors or 0-persona results ──
    MAX_RETRIES = 3
    BASE_TEMPERATURE = 0.0
    last_error = None

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            temperature = BASE_TEMPERATURE

            response = openai_client.chat.completions.create(
                model=OPENAI_MODEL_PERSONA_GEN,
                messages=[{'role': 'user', 'content': prompt}],
                response_format={'type': 'json_object'},
                max_tokens=12000,
                temperature=temperature,
                top_p=1,
            )

            result = json.loads(response.choices[0].message.content)
            personas = result.get('personas') or []
            icp_analysis = result.get('icp_analysis', {})

            if personas:
                # Success — attach signal data and return
                icp_analysis['top_distinctive_traits'] = icp_signals['top_distinctive_traits']
                icp_analysis['exclusion_signals'] = icp_signals['exclusion_signals']

                if attempt > 1:
                    logger.info(
                        f"  [{segment_name}] Persona generation succeeded on attempt {attempt} "
                        f"({len(personas)} personas, temp={temperature:.2f})"
                    )

                return {
                    'num_personas': len(personas),
                    'reasoning': result.get('reasoning', ''),
                    'personas': personas,
                    'icp_analysis': icp_analysis,
                }

            # LLM returned 0 personas — retry
            logger.warning(
                f"  [{segment_name}] Attempt {attempt}/{MAX_RETRIES}: "
                f"LLM returned 0 personas (temp={temperature:.2f}), "
                f"{'retrying...' if attempt < MAX_RETRIES else 'giving up.'}"
            )

        except Exception as e:
            last_error = e
            logger.warning(
                f"  [{segment_name}] Attempt {attempt}/{MAX_RETRIES} failed: "
                f"{type(e).__name__}: {e}"
            )
            if attempt < MAX_RETRIES:
                backoff = 2 ** attempt
                logger.info(f"  [{segment_name}] Retrying in {backoff}s...")
                time.sleep(backoff)
                continue

    # All retries exhausted
    logger.error(
        f"  [{segment_name}] Persona generation failed after {MAX_RETRIES} attempts"
        f"{f' (last error: {last_error})' if last_error else ' (0 personas each time)'}"
    )
    return {
        'num_personas': 0,
        'personas': [],
        'icp_analysis': icp_signals,
    }


# ═══════════════════════════════════════════════════════
# Hash Validation Helpers (V2 — uses API trait_hash)
# ═══════════════════════════════════════════════════════

def _extract_hashes_from_expression(expr_str: str) -> List[str]:
    """Parse hash tokens from a boolean expression string."""
    if not expr_str or not isinstance(expr_str, str):
        return []

    cleaned = expr_str.replace('AND NOT', ' ').replace('AND', ' ').replace('OR', ' ')
    cleaned = cleaned.replace('(', ' ').replace(')', ' ')
    tokens = [t.strip() for t in cleaned.split() if t.strip()]
    return [t for t in tokens if len(t) > 10]


def _rebuild_expression(expr_str: str, valid_hashes: set) -> str:
    """Remove invalid hashes from a boolean expression."""
    if not expr_str or not isinstance(expr_str, str):
        return expr_str

    result = expr_str
    for h in _extract_hashes_from_expression(expr_str):
        if h not in valid_hashes:
            result = result.replace(f'AND NOT {h}', '')
            result = result.replace(f'AND {h}', '')
            result = result.replace(f'OR {h}', '')
            result = result.replace(h, '')

    # Clean up whitespace
    result = ' '.join(result.split())

    # Remove trailing/leading operators
    for op in ['AND NOT', 'AND', 'OR']:
        result = result.strip()
        if result.endswith(op):
            result = result[:-len(op)].strip()
        if result.startswith(op):
            result = result[len(op):].strip()

    return result.strip()


def validate_persona_hashes(
    persona_result: Dict,
    lift_scores: List[Dict],
) -> Dict:
    """Stage 2.5: Cross-check every hash the LLM returned against real lift_scores.

    Uses API-provided trait_hash directly (not computed MD5).
    Validates both key_traits hashes AND expression hashes.

    Args:
        persona_result: Output from generate_personas_from_traits
        lift_scores: Raw lift scores from API (must have 'trait_hash' field)

    Returns:
        Validated persona_result with invalid hashes removed
    """
    valid_hashes = {t['trait_hash'] for t in lift_scores if t.get('trait_hash')}
    report = {'total': 0, 'valid': 0, 'invalid': 0, 'expr_cleaned': 0}

    for persona in persona_result.get('personas', []):
        pname = persona.get('name', '?')
        original = persona.get('key_traits', [])
        validated = []

        for trait in original:
            report['total'] += 1
            # Accept cluster_hash (new format) or trait_hash (legacy fallback)
            trait_hash_val = trait.get('cluster_hash', '') or trait.get('trait_hash', '')
            if trait_hash_val in valid_hashes:
                validated.append(trait)
                report['valid'] += 1
            else:
                report['invalid'] += 1

        removed = len(original) - len(validated)
        if removed:
            print(f"    ⚠ {pname}: removed {removed}/{len(original)} invalid hashes, {len(validated)} remain")
        else:
            print(f"    ✅ {pname}: all {len(validated)} hashes valid")

        persona['key_traits'] = validated

        # Validate expression hashes
        for expr_type in ['precision', 'balanced', 'reach']:
            expr = persona.get('expressions', {}).get(expr_type, '')
            if expr:
                invalid_in_expr = [
                    h for h in _extract_hashes_from_expression(expr)
                    if h not in valid_hashes
                ]
                if invalid_in_expr:
                    persona['expressions'][expr_type] = _rebuild_expression(expr, valid_hashes)
                    report['expr_cleaned'] += 1

    pct = (report['valid'] / report['total'] * 100) if report['total'] > 0 else 100
    print(f"  Hash validation: {report['valid']}/{report['total']} valid ({pct:.0f}%), "
          f"{report['expr_cleaned']} expressions cleaned")

    persona_result['validation_report'] = report
    return persona_result
