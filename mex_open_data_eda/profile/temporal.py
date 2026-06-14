"""Temporal column analysis — adaptive buckets by span."""

from __future__ import annotations

import pandas as pd


def temporal_profile(series: pd.Series) -> dict:
    # Some CSVs carry values that pandas can't represent (year 9999, etc.).
    # We catch them, drop them, and keep going.
    try:
        parsed = pd.to_datetime(series, errors="coerce", utc=True)
    except (pd.errors.OutOfBoundsDatetime, ValueError, OverflowError):
        # Fall back to a slower, value-by-value coercion that silently drops
        # the offending rows.
        def _safe(v):
            try:
                return pd.Timestamp(v, tz="UTC")
            except Exception:
                return pd.NaT

        parsed = series.map(_safe)
    parsed = parsed.dropna()
    if parsed.empty:
        return {}

    span_days = (parsed.max() - parsed.min()).days
    if span_days <= 90:
        rule, fmt = "D", "%Y-%m-%d"
    elif span_days <= 4 * 365:
        rule, fmt = "M", "%Y-%m"
    else:
        rule, fmt = "Y", "%Y"

    counts = (
        parsed.dt.tz_convert("UTC").dt.to_period(rule).value_counts().sort_index()
    )
    return {
        "min": parsed.min().isoformat(),
        "max": parsed.max().isoformat(),
        "bucket": rule,
        "buckets": [
            {"period": str(p), "count": int(c)} for p, c in counts.items()
        ],
    }
