"""
Stadium Distance Calculation — V2
Calculates geodesic distances from enriched CSV _address column to configured stadiums.
Uses geopy for accurate geodesic distance calculations.

Ported from test_full_pipeline_v2_end_to_end.ipynb:
  - Handles _address as JSON array of address objects (not just dict)
  - Includes full output fields: stadium_address, with_valid_distance, without_distance,
    total_in_category, min/max_distance_miles
  - Tracks all_distances (uncapped) for min/max, capped distances for median/mean
"""
import json
import numpy as np
import pandas as pd
from typing import Dict, Any
from collections import Counter
from geopy.distance import geodesic
from core.config import STADIUMS, DISTANCE_BINS, DISTANCE_LABELS, MEDIAN_MEAN_CAP_MILES


def _parse_address_json(row):
    """Parse the _address enrichment column from a CSV row.

    V2 API returns _address as a JSON array of address objects,
    each with latitude/longitude. Falls back to dict parsing.
    """
    val = row.get('_address')
    if pd.isna(val) or not val:
        return None
    try:
        parsed = json.loads(val) if isinstance(val, str) else val
    except (json.JSONDecodeError, TypeError):
        return None

    # Handle list of address objects — return first address
    if isinstance(parsed, list) and parsed:
        return parsed[0] if isinstance(parsed[0], dict) else None
    elif isinstance(parsed, dict):
        return parsed
    return None


def calculate_stadium_distances(df_subset, stadiums: Dict = None) -> Dict[str, Any]:
    """Calculate distances from _address column to each configured stadium.

    Ported from V2 notebook: handles _address as JSON array, includes full
    output fields matching API expected structure.

    Args:
        df_subset: DataFrame with _address enrichment column
        stadiums: Override stadium config (defaults to config.STADIUMS)

    Returns:
        Dict keyed by stadium slug with distance_ranges, median, mean,
        with_valid_distance, without_distance, total_in_category, min/max
    """
    if stadiums is None:
        stadiums = STADIUMS

    total_in_category = len(df_subset)
    results = {}

    for slug, stadium_info in stadiums.items():
        stadium_coords = stadium_info['coords']
        distances = []       # Capped at MEDIAN_MEAN_CAP_MILES (for median/mean)
        all_distances = []   # Uncapped (for min/max and binning)

        for _, row in df_subset.iterrows():
            addr = _parse_address_json(row)
            if addr is None:
                continue

            lat = addr.get('latitude') or addr.get('lat')
            lon = addr.get('longitude') or addr.get('lon') or addr.get('lng')
            if lat is None or lon is None:
                continue

            try:
                d = geodesic((float(lat), float(lon)), stadium_coords).miles
                all_distances.append(d)
                if d <= MEDIAN_MEAN_CAP_MILES:
                    distances.append(d)
            except (ValueError, TypeError):
                continue

        with_valid = len(all_distances)
        without_distance = total_in_category - with_valid

        if not distances:
            results[slug] = {
                'stadium_name': stadium_info['stadium_name'],
                'stadium_address': stadium_info.get('stadium_address', ''),
                'with_valid_distance': with_valid,
                'without_distance': without_distance,
                'total_in_category': total_in_category,
                'distance_ranges': {},
            }
            continue

        # Bin all distances (uncapped) into ranges
        buckets = Counter()
        for d in all_distances:
            for i, upper in enumerate(DISTANCE_BINS[1:]):
                if d <= upper:
                    buckets[DISTANCE_LABELS[i]] += 1
                    break

        distance_ranges = {
            lbl: {
                'count': buckets.get(lbl, 0),
                'percentage': f'{buckets.get(lbl, 0) / with_valid * 100:.1f}%',
            }
            for lbl in DISTANCE_LABELS
            if buckets.get(lbl, 0) > 0
        }

        results[slug] = {
            'stadium_name': stadium_info['stadium_name'],
            'stadium_address': stadium_info.get('stadium_address', ''),
            'with_valid_distance': with_valid,
            'without_distance': without_distance,
            'total_in_category': total_in_category,
            'median_distance_miles': round(float(np.median(distances)), 2),
            'mean_distance_miles': round(float(np.mean(distances)), 2),
            'min_distance_miles': round(float(np.min(all_distances)), 2),
            'max_distance_miles': round(float(np.max(all_distances)), 2),
            'mean_calculation_note': f'Mean/median calculated for distances \u2264{MEDIAN_MEAN_CAP_MILES} miles only',
            'distance_ranges': distance_ranges,
        }

    return results
