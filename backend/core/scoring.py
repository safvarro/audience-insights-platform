"""
Persona Scoring — score leads against LLM-generated personas.
Ported from V2 notebook (watt_data_pipeline_detailed_v2 / test_full_pipeline_v2_end_to_end).
"""
import json
import pandas as pd
from typing import Dict, List, Any

from core.config import (
    NAME_WEIGHT, VALUE_WEIGHT, PERSONA_THRESHOLD,
    SEPARATION_THRESHOLD, MAX_PERSONAS_PER_LEAD, DOMAIN_COLUMNS,
)


def _parse_domain_json_cell(cell_value) -> Dict[str, Any]:
    """Parse a single domain JSON cell value into {trait_name: trait_value} dict.
    Handles nested {value: X} objects and top-level scalars."""
    if pd.isna(cell_value) or cell_value == '' or cell_value == '{}':
        return {}
    try:
        raw = json.loads(cell_value) if isinstance(cell_value, str) else cell_value
    except (json.JSONDecodeError, TypeError):
        return {}
    if not isinstance(raw, dict):
        return {}
    traits = {}
    for key, val in raw.items():
        if key in ('attribute_domain', 'attribute_name', 'attribute_value',
                    'attribute_data_type', 'source_date', 'vendor'):
            continue
        if isinstance(val, dict) and 'value' in val:
            traits[key] = val['value']
        elif not isinstance(val, dict):
            traits[key] = val
    return traits


def _normalize_value(v) -> str:
    """Normalize a trait value for comparison.
    Handles bool/str mismatches: True/'true'/True all match."""
    if isinstance(v, bool):
        return str(v).lower()
    if isinstance(v, (int, float)):
        return str(v).lower()
    return str(v).strip().lower()


def score_lead_against_persona(lead_traits_by_domain: Dict, persona: Dict) -> float:
    """Score one lead against one persona using 2-tier value-aware matching.

    Per unique trait (de-duplicated by domain+name):
      Name exists + value matches:  (NAME_WEIGHT + VALUE_WEIGHT) * lift
      Name exists, wrong value:      NAME_WEIGHT * lift
      Name missing:                  0

    Returns score in range 0.0 to 1.0.
    """
    key_traits = persona.get('key_traits', persona.get('traits', []))
    if not key_traits:
        return 0.0

    # De-duplicate by (domain, trait_name) — pick highest lift for each
    seen: Dict = {}
    for kt in key_traits:
        key = (kt.get('domain', ''), kt.get('name', ''))
        if key not in seen or kt.get('lift', 1.0) > seen[key].get('lift', 1.0):
            seen[key] = kt
    unique_traits = list(seen.values())

    weighted_credit = 0.0
    total_lift = 0.0
    for kt in unique_traits:
        domain = kt.get('domain', '')
        trait_name = kt.get('name', '')
        expected_value = kt.get('value', '')
        lift = max(kt.get('lift', 1.0), 1.0)
        total_lift += lift

        domain_traits = lead_traits_by_domain.get(domain, {})
        if trait_name in domain_traits:
            actual = domain_traits[trait_name]
            name_credit = NAME_WEIGHT * lift
            value_credit = VALUE_WEIGHT * lift if _normalize_value(actual) == _normalize_value(expected_value) else 0.0
            weighted_credit += name_credit + value_credit

    max_possible = (NAME_WEIGHT + VALUE_WEIGHT) * total_lift
    return round(weighted_credit / max_possible, 4) if max_possible > 0 else 0.0


def score_leads_against_personas(
    df_cat: pd.DataFrame,
    personas: List[Dict],
    lift_scores: List[Dict],
) -> pd.DataFrame:
    """Score category rows against category-specific personas.

    Adds columns: persona_primary, persona_primary_score, persona_all,
    persona_count, persona_scores_all.

    Uses SEPARATION_THRESHOLD for Multi-Persona assignment.
    """
    persona_primary_list = []
    persona_score_list = []
    persona_all_list = []
    persona_count_list = []
    persona_scores_all_list = []
    total_rows = len(df_cat)

    for idx, (_, row) in enumerate(df_cat.iterrows()):
        entity_id = row.get('_entity_id')
        if pd.isna(entity_id):
            persona_primary_list.append(None)
            persona_score_list.append(None)
            persona_all_list.append(json.dumps([]))
            persona_count_list.append(0)
            persona_scores_all_list.append(json.dumps({}))
            continue

        # Parse all domain JSON columns once per lead
        lead_traits: Dict[str, Dict] = {}
        for domain, col in DOMAIN_COLUMNS.items():
            if col in df_cat.columns:
                lead_traits[domain] = _parse_domain_json_cell(row.get(col))

        # Score against each persona
        scores: Dict[str, float] = {}
        for p in personas:
            scores[p['name']] = score_lead_against_persona(lead_traits, p)

        # Determine best persona
        best_name = max(scores, key=scores.get) if scores else None
        best_score = scores[best_name] if best_name else 0.0

        # Separation threshold: if top 2 within threshold, assign Multi-Persona
        if best_score > 0 and len(scores) >= 2:
            sorted_scores = sorted(scores.values(), reverse=True)
            if (sorted_scores[0] - sorted_scores[1]) / sorted_scores[0] < SEPARATION_THRESHOLD:
                best_name = 'Multi-Persona'
        elif best_score <= 0:
            best_name = 'Unmatched'

        # Top personas above threshold, capped to MAX_PERSONAS_PER_LEAD (default: 2)
        qualifying = sorted(
            [name for name, sc in scores.items() if sc >= PERSONA_THRESHOLD],
            key=lambda n: scores[n],
            reverse=True,
        )[:MAX_PERSONAS_PER_LEAD]

        persona_primary_list.append(best_name)
        persona_score_list.append(best_score)
        persona_all_list.append(json.dumps(qualifying))
        persona_count_list.append(len(qualifying))
        persona_scores_all_list.append(json.dumps(scores))

        if (idx + 1) % 2000 == 0:
            print(f'    Scored {idx + 1:,} / {total_rows:,} leads')

    df_cat = df_cat.copy()
    df_cat['persona_primary'] = persona_primary_list
    df_cat['persona_primary_score'] = persona_score_list
    df_cat['persona_all'] = persona_all_list
    df_cat['persona_count'] = persona_count_list
    df_cat['persona_scores_all'] = persona_scores_all_list
    return df_cat


def calculate_persona_overlap(
    df_cat_scored: pd.DataFrame,
    personas: List[Dict],
) -> Dict[str, Dict[str, str]]:
    """% of customers with Persona A (in persona_all) who also have Persona B.
    Measures true co-occurrence, not just primary persona overlap."""
    pnames = [p['name'] for p in personas]
    parsed_all = df_cat_scored['persona_all'].apply(
        lambda x: json.loads(x) if isinstance(x, str) else []
    )
    matrix: Dict[str, Dict[str, str]] = {}
    for pname in pnames:
        has_pname = parsed_all.apply(lambda lst: pname in lst)
        n = has_pname.sum()
        matrix[pname] = {}
        if n == 0:
            continue
        for other in pnames:
            if other == pname:
                continue
            has_both = parsed_all[has_pname].apply(lambda lst: other in lst).sum()
            matrix[pname][other] = f'{has_both / n * 100:.1f}%'
    return matrix
