"""
Data Processing Utilities
Functions for data normalization and transformation
"""
import re
import math
from typing import Optional, Any


def normalize_phone(phone) -> str:
    """
    Normalize phone number to consistent format
    
    Args:
        phone: Phone number in various formats
    
    Returns:
        Normalized phone string (+1XXXXXXXXXX) or empty string
    """
    import pandas as pd
    
    if pd.isna(phone) or phone == "":
        return ""
    
    phone_str = str(phone).lower()
    
    # Remove extensions
    phone_str = re.sub(r'\s*(ext\.?|extension|x)\s*\d+.*$', '', phone_str, flags=re.IGNORECASE)
    
    # Extract digits only
    digits = re.sub(r'\D', '', phone_str)
    
    if not digits or len(digits) < 10:
        return ""
    
    # Handle 11-digit numbers (with country code 1)
    if len(digits) >= 11 and digits[0] == '1':
        digits = digits[:11]
    else:
        digits = digits[:10]
    
    # Format as +1XXXXXXXXXX or +XXXXXXXXXXX
    if len(digits) == 10:
        return f"+1{digits}"
    elif len(digits) == 11:
        return f"+{digits}"
    else:
        return ""


def normalize_category(category: str) -> str:
    """
    Normalize category name for flexible matching
    Handles plurals, case sensitivity, and whitespace

    Args:
        category: Category name to normalize

    Returns:
        Normalized category name
    """
    if not category:
        return category

    normalized = category.strip().title()

    # Handle plurals (but not for specific words)
    if normalized.endswith('s') and normalized not in ["Employees", "Sic Codes"]:
        normalized = normalized[:-1]

    return normalized


def assign_sales_rep(lead_id: str, sales_reps: list) -> str:
    """
    Assign a sales rep based on lead ID hash for consistency
    
    Args:
        lead_id: Lead identifier
        sales_reps: List of sales rep names
    
    Returns:
        Assigned sales rep name
    """
    return sales_reps[hash(lead_id) % len(sales_reps)]


def sanitize_slack_message(text: str) -> str:
    """
    Sanitize markdown formatting for Slack compatibility
    
    Args:
        text: Message text with markdown
    
    Returns:
        Slack-compatible text
    """
    if not text:
        return text
    # Convert markdown bold (**text**) to Slack bold (*text*)
    return re.sub(r'\*\*([^\*]+)\*\*', r'*\1*', text)


def sanitize_nan(obj: Any) -> Any:
    """
    Recursively replace NaN/Infinity with None for safe JSONB storage.
    
    PostgreSQL JSONB doesn't support NaN or Infinity values.
    This function walks through dicts and lists, replacing any
    float NaN or Infinity with None.
    
    Args:
        obj: Any Python object (dict, list, float, etc.)
    
    Returns:
        Same structure with NaN/Infinity replaced by None
    """
    if isinstance(obj, dict):
        return {k: sanitize_nan(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [sanitize_nan(item) for item in obj]
    elif isinstance(obj, float) and (math.isnan(obj) or math.isinf(obj)):
        return None
    return obj


def clean_json(data: Any) -> dict:
    """
    Safe JSONB converter - ensures data is a dict for JSONB storage.
    
    Returns empty dict if data is not a dict.
    Also applies sanitize_nan to clean up NaN values.
    
    Args:
        data: Input data
    
    Returns:
        Clean dict safe for JSONB storage
    """
    if not isinstance(data, dict):
        return {}
    return sanitize_nan(data)


# ═══════════════════════════════════════════════════════
# V2 Pipeline Helpers
# ═══════════════════════════════════════════════════════

def normalize_category_name(category) -> str:
    """Normalize category names: remove slashes, normalize whitespace.
    Example: 'GROUP / DISCOUNT' → 'GROUP DISCOUNT'"""
    import pandas as pd
    if pd.isna(category):
        return 'Unknown'
    category_str = str(category).strip().replace('/', ' ')
    return ' '.join(category_str.split())


def safe_val(val):
    """Convert NaN to None for DB storage."""
    import pandas as pd
    return None if pd.isna(val) else val


