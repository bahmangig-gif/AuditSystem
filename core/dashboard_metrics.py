"""Shared, deterministic calculation rules for dashboard and report KPIs.

This module intentionally contains only small, read-only primitives. Domain
services keep ownership of their status vocabularies and risk thresholds.
"""

from core.text_normalization import normalize_persian_text


def percentage(numerator, denominator, *, decimals=0):
    """Return a safe percentage, using the project's established round rule."""
    try:
        numerator = float(numerator or 0)
        denominator = float(denominator or 0)
        decimals = int(decimals)
    except (TypeError, ValueError, OverflowError):
        raise ValueError("مقادیر محاسبه درصد معتبر نیستند.")
    if denominator <= 0:
        return 0.0 if decimals else 0
    return round((numerator * 100.0) / denominator, decimals)


def status_matches(value, statuses):
    """Compare a status against a domain-owned set with Persian normalization."""
    normalized_value = normalize_persian_text(value)
    if not normalized_value:
        return False
    return normalized_value in {normalize_persian_text(item) for item in statuses}
