"""
Data Enrichment Functions — V2
Extract demographics, firmographics, and behavioral insights from enriched CSV data.
"""
import json
import random
from typing import List, Dict, Any
from collections import Counter
from core.config import (
    GENERATION_FALLBACK_OPTIONS,
    GENERATION_FALLBACK_MILLENNIAL_PROBABILITY,
)


# ═══════════════════════════════════════════════════════
# Shared Utilities (unchanged)
# ═══════════════════════════════════════════════════════

def calculate_percentages(counter_dict: Dict, total: int) -> Dict[str, Dict]:
    """Calculate percentages from counter dictionary"""
    if total == 0:
        return {}
    result = {}
    for key, count in counter_dict.items():
        if key is not None:
            result[key] = {
                'count': count,
                'percentage': f"{(count / total) * 100:.1f}%"
            }
    return result


def calculate_percentages_with_others(counter_dict: Dict, total: int) -> Dict[str, Dict]:
    """Calculate percentages and add 'Others' row for profiles with missing data.
    Matches V2 notebook calculate_pct_with_others()."""
    if total == 0:
        return {}
    result = {}
    for key, count in counter_dict.items():
        if key is not None:
            result[key] = {
                'count': count,
                'percentage': f"{(count / total) * 100:.1f}%"
            }
    others = total - sum(counter_dict.values())
    if others > 0:
        result['Others'] = {'count': others, 'percentage': f"{(others / total) * 100:.1f}%"}
    return result


def parse_generation_to_age_range(generation_string: str, current_year: int = 2026) -> Dict[str, Any]:
    """Parse generation string to age range"""
    import re
    if not generation_string:
        return None
    match = re.search(r'\((\d{4})-(\d{4})\)', generation_string)
    if match:
        start_year = int(match.group(1))
        end_year = int(match.group(2))
        min_age = current_year - end_year
        max_age = current_year - start_year
        return {
            'birth_years': f"{start_year}-{end_year}",
            'age_range': f"{min_age}-{max_age} years",
            'min_age': min_age,
            'max_age': max_age,
            'avg_age': (min_age + max_age) // 2,
            'generation_name': generation_string
        }
    return None


def categorize_age(age: int) -> str:
    """Categorize age into demographic groups"""
    if age < 18:
        return "Youth (Under 18)"
    if age < 30:
        return "Young Adult (18-29)"
    if age < 45:
        return "Adult (30-44)"
    if age < 60:
        return "Middle Age (45-59)"
    return "Senior (60+)"


def _assign_missing_generations(missing_count, generations, age_data):
    """Fill in generation data for rows missing generation (2:1 Millennial / Gen Z)."""
    millennial = GENERATION_FALLBACK_OPTIONS[0]
    gen_z = GENERATION_FALLBACK_OPTIONS[1]
    for _ in range(missing_count):
        pick = millennial if random.random() < GENERATION_FALLBACK_MILLENNIAL_PROBABILITY else gen_z
        generations.append(pick["label"])
        age_data.append(pick["age_info"])


# ═══════════════════════════════════════════════════════
# CSV Domain Parsing Helpers
# ═══════════════════════════════════════════════════════

def _parse_csv_domain(row, col):
    """Parse a V2 enrichment column from a DataFrame row. Returns {} on failure."""
    import pandas as pd
    val = row.get(col) if hasattr(row, 'get') else None
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return {}
    try:
        return json.loads(val) if isinstance(val, str) else (val if isinstance(val, dict) else {})
    except (json.JSONDecodeError, TypeError):
        return {}


def _safe_domain_val(val):
    """Extract value from a domain field. Handles both direct values and {value: X} wrappers."""
    if isinstance(val, dict) and 'value' in val:
        return val['value']
    return val


def _is_truthy(val) -> bool:
    """Check if a domain field is truthy (handles str/bool/int)."""
    if isinstance(val, dict):
        val = val.get('value', val)
    if isinstance(val, bool):
        return val
    if isinstance(val, str):
        return val.lower() in ('true', '1', 'yes')
    if isinstance(val, (int, float)):
        return val > 0
    return False


# ═══════════════════════════════════════════════════════
# CSV-Based Extractor Functions
# ═══════════════════════════════════════════════════════

def _extract_demographics_csv(df_subset, total):
    """Extract demographic insights from enriched CSV rows (_demographic column)."""
    generations, age_data, genders, education = [], [], [], []
    marital_status, religions, ethnic_groups = [], [], []
    missing_gen = 0

    for _, row in df_subset.iterrows():
        demo = _parse_csv_domain(row, '_demographic')
        if not demo:
            missing_gen += 1
            continue

        gen_val = _safe_domain_val(demo.get('generation'))
        if gen_val:
            generations.append(str(gen_val))
            ai = parse_generation_to_age_range(str(gen_val))
            if ai:
                age_data.append(ai)
            else:
                missing_gen += 1
        else:
            missing_gen += 1

        for field, lst in [('gender', genders), ('education', education),
                           ('marital_status', marital_status), ('religion', religions),
                           ('ethnic_group', ethnic_groups)]:
            v = _safe_domain_val(demo.get(field))
            if v:
                lst.append(str(v))

    if missing_gen > 0:
        _assign_missing_generations(missing_gen, generations, age_data)

    age_cats = [categorize_age(a['avg_age']) for a in age_data]
    avg_age = sum(a['avg_age'] for a in age_data) // len(age_data) if age_data else None

    gen_counter = Counter(generations)
    age_insights = {'by_generation': {}, 'by_age_category': calculate_percentages(Counter(age_cats), total), 'average_age_estimate': avg_age}
    for gen, count in gen_counter.items():
        ai = parse_generation_to_age_range(gen)
        if ai:
            age_insights['by_generation'][gen] = {'count': count, 'percentage': f"{(count/total)*100:.1f}%", 'age_range': ai['age_range'], 'avg_age': ai['avg_age']}

    # Marital status: percentage based on profiles with data only (no Others) — matches V2 notebook
    mar_total = len(marital_status)
    mar_counter = Counter(marital_status)
    mar_result = {s: {'count': c, 'percentage': f'{c/mar_total*100:.1f}%'}
                  for s, c in mar_counter.items()} if mar_total > 0 else {}

    return {
        'age_insights': age_insights,
        'gender_distribution': calculate_percentages_with_others(Counter(genders), total),
        'education_levels': calculate_percentages_with_others(Counter(education), total),
        'marital_status': mar_result,
        'religions': calculate_percentages_with_others(Counter(religions), total),
        'ethnic_groups': calculate_percentages_with_others(Counter(ethnic_groups), total),
        'most_common_generation': gen_counter.most_common(1)[0] if gen_counter else None,
        'most_common_education': Counter(education).most_common(1)[0] if education else None,
    }


def _extract_firmographics_csv(df_subset, total):
    """Extract firmographic insights from _employment column."""
    occ_cats, occs = [], []
    for _, row in df_subset.iterrows():
        emp = _parse_csv_domain(row, '_employment')
        v = _safe_domain_val(emp.get('occupation_category'))
        if v:
            occ_cats.append(str(v))
        v2 = _safe_domain_val(emp.get('attribute_value'))
        if v2:
            occs.append(str(v2))
    return {
        'occupation_categories': calculate_percentages(Counter(occ_cats), total),
        'specific_occupations': calculate_percentages(Counter(occs), total),
        'most_common_category': Counter(occ_cats).most_common(1)[0] if occ_cats else None,
    }


def _extract_financial_csv(df_subset, total):
    """Extract financial insights from _financial column."""
    inc, cred, don_sz = [], [], []
    donors = investors = cards = 0
    for _, row in df_subset.iterrows():
        f = _parse_csv_domain(row, '_financial')
        v = _safe_domain_val(f.get('individual_income_range'))
        if v: inc.append(str(v))
        v = _safe_domain_val(f.get('credit_rating_range'))
        if v: cred.append(str(v))
        v = _safe_domain_val(f.get('avg_donation_size'))
        if v: don_sz.append(str(v))
        if _is_truthy(f.get('is_charitable_donor')): donors += 1
        if _is_truthy(f.get('has_investments')): investors += 1
        if _is_truthy(f.get('owns_credit_card')): cards += 1
    return {
        'income_distribution': calculate_percentages(Counter(inc), total),
        'credit_ratings': calculate_percentages(Counter(cred), total),
        'donation_sizes': calculate_percentages(Counter(don_sz), total),
        'charitable_donor_rate': f"{(donors/total)*100:.1f}%" if total else "0%",
        'investor_rate': f"{(investors/total)*100:.1f}%" if total else "0%",
        'credit_card_ownership': f"{(cards/total)*100:.1f}%" if total else "0%",
        'most_common_income': Counter(inc).most_common(1)[0] if inc else None,
    }


def _extract_behavioral_csv(df_subset, total):
    """Extract behavioral / charitable insights from _financial column."""
    causes, freq = [], []
    donors = 0
    cause_fields = [
        ('donated_health_cause', 'Health'), ('donated_animal_cause', 'Animal'),
        ('donated_environmental_cause', 'Environmental'), ('donated_childrens_cause', "Children's"),
        ('donated_arts_cultural_cause', 'Arts & Cultural'), ('donated_veterans_cause', 'Veterans'),
        ('donated_religious_cause', 'Religious'),
    ]
    for _, row in df_subset.iterrows():
        f = _parse_csv_domain(row, '_financial')
        if _is_truthy(f.get('is_charitable_donor')):
            donors += 1
            for field, label in cause_fields:
                if _is_truthy(f.get(field)):
                    causes.append(label)
        v = _safe_domain_val(f.get('number_donations'))
        if v: freq.append(str(v))
    return {
        'charitable_behavior': {
            'active_donor_rate': f"{(donors/total)*100:.1f}%" if total else "0%",
            'top_causes_supported': calculate_percentages(Counter(causes), len(causes)) if causes else {},
            'donation_frequency': calculate_percentages(Counter(freq), total),
            'most_supported_cause': Counter(causes).most_common(1)[0] if causes else None,
        }
    }


def _extract_household_csv(df_subset, total):
    """Extract household insights from _household + _lifestyle columns."""
    inc, nws = [], []
    kids = owners = 0
    for _, row in df_subset.iterrows():
        hh = _parse_csv_domain(row, '_household')
        v = _safe_domain_val(hh.get('household_income_range'))
        if v: inc.append(str(v))
        v = _safe_domain_val(hh.get('household_net_worth_range'))
        if v: nws.append(str(v))
        if _is_truthy(hh.get('has_children_in_household')): kids += 1
        ls = _parse_csv_domain(row, '_lifestyle')
        if _is_truthy(ls.get('is_home_owner')): owners += 1
    return {
        'household_income_distribution': calculate_percentages(Counter(inc), total),
        'net_worth_distribution': calculate_percentages(Counter(nws), total),
        'families_with_children': f"{(kids/total)*100:.1f}%" if total else "0%",
        'home_ownership_rate': f"{(owners/total)*100:.1f}%" if total else "0%",
        'most_common_net_worth': Counter(nws).most_common(1)[0] if nws else None,
    }


def _extract_interests_csv(df_subset, total):
    """Extract interest insights from _interest column."""
    interests = []
    for _, row in df_subset.iterrows():
        idata = _parse_csv_domain(row, '_interest')
        for k, v in idata.items():
            if k.startswith('interested_') and _is_truthy(v):
                interests.append(k.replace('interested_', '').replace('_', ' ').title())
    counts = Counter(interests)
    return {
        'top_interests': calculate_percentages(counts, total),
        'total_unique_interests': len(counts),
        'most_popular_interest': counts.most_common(1)[0] if interests else None,
    }


def _extract_lifestyle_csv(df_subset, total):
    """Extract lifestyle insights from _lifestyle column."""
    pets = trav = health = invs = 0
    for _, row in df_subset.iterrows():
        ls = _parse_csv_domain(row, '_lifestyle')
        if _is_truthy(ls.get('is_pet_owner')): pets += 1
        if _is_truthy(ls.get('is_vacation_traveler')): trav += 1
        if _is_truthy(ls.get('is_health_conscious')): health += 1
        if _is_truthy(ls.get('is_investor')): invs += 1
    return {
        'pet_ownership': f"{(pets/total)*100:.1f}%" if total else "0%",
        'vacation_travelers': f"{(trav/total)*100:.1f}%" if total else "0%",
        'health_conscious': f"{(health/total)*100:.1f}%" if total else "0%",
        'investors': f"{(invs/total)*100:.1f}%" if total else "0%",
    }


def _extract_political_csv(df_subset, total):
    """Extract political insights from _political column."""
    affs = []
    conts = 0
    for _, row in df_subset.iterrows():
        pol = _parse_csv_domain(row, '_political')
        v = _safe_domain_val(pol.get('political_party_affiliation'))
        if v: affs.append(str(v))
        if _is_truthy(pol.get('is_political_contributor')): conts += 1
    return {
        'party_affiliations': calculate_percentages(Counter(affs), total),
        'political_contributor_rate': f"{(conts/total)*100:.1f}%" if total else "0%",
        'most_common_affiliation': Counter(affs).most_common(1)[0] if affs else None,
    }


def _extract_purchase_csv(df_subset, total):
    """Extract purchase behavior from _purchase column."""
    purchases = []
    fields = [
        'purchased_clothing', 'purchased_books', 'purchased_jewelry',
        'purchased_cosmetics', 'purchased_gifts', 'purchased_home_improvement',
        'purchased_health_beauty_products', 'purchased_childrens_products',
    ]
    for _, row in df_subset.iterrows():
        pdata = _parse_csv_domain(row, '_purchase')
        for f in fields:
            if _is_truthy(pdata.get(f)):
                purchases.append(f.replace('purchased_', '').replace('_', ' ').title())
    counts = Counter(purchases)
    return {
        'top_purchases': calculate_percentages(counts, total),
        'most_common_purchase': counts.most_common(1)[0] if purchases else None,
    }


def _extract_content_csv(df_subset, total):
    """Extract content consumption from _content column."""
    mags = readers = 0
    topics = []
    for _, row in df_subset.iterrows():
        c = _parse_csv_domain(row, '_content')
        if _is_truthy(c.get('subscribes_magazines')): mags += 1
        if _is_truthy(c.get('reads_avid_reader')): readers += 1
        for k, v in c.items():
            if k.startswith('reads_') and _is_truthy(v):
                topics.append(k.replace('reads_', '').replace('_', ' ').title())
    return {
        'magazine_subscriber_rate': f"{(mags/total)*100:.1f}%" if total else "0%",
        'avid_reader_rate': f"{(readers/total)*100:.1f}%" if total else "0%",
        'top_reading_topics': calculate_percentages(Counter(topics), total),
    }


# ═══════════════════════════════════════════════════════
# Master Extraction Function
# ═══════════════════════════════════════════════════════

def extract_enriched_insights_from_csv(df_subset, label: str = 'segment') -> Dict[str, Any]:
    """Extract all enriched insights from a V2 enriched CSV DataFrame.

    Same output shape as the old generate_icp_insights() so the frontend
    and ICP storage work unchanged.

    Args:
        df_subset: DataFrame with _demographic, _financial, etc. columns
        label: Label for summary (e.g. segment name)

    Returns:
        Structured insights dict suitable for ICPTemplate.enriched_insights
    """
    import pandas as pd
    total = len(df_subset)
    if total == 0:
        return {"summary": {"total_profiles": 0, "matched_profiles": 0, "label": label}}

    matched = int(df_subset['_entity_id'].notna().sum()) if '_entity_id' in df_subset.columns else 0

    return {
        "summary": {"total_profiles": total, "matched_profiles": matched, "label": label},
        "demographics": _extract_demographics_csv(df_subset, total),
        "firmographics": _extract_firmographics_csv(df_subset, total),
        "financial": _extract_financial_csv(df_subset, total),
        "behavioral": _extract_behavioral_csv(df_subset, total),
        "household": _extract_household_csv(df_subset, total),
        "interests": _extract_interests_csv(df_subset, total),
        "lifestyle": _extract_lifestyle_csv(df_subset, total),
        "political": _extract_political_csv(df_subset, total),
        "purchase_behavior": _extract_purchase_csv(df_subset, total),
        "content_consumption": _extract_content_csv(df_subset, total),
    }
