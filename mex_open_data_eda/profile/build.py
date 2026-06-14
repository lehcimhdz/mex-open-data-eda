"""Top-level profile builder — composes the per-column + global analyses."""

from __future__ import annotations

import pandas as pd

from .clusters import maybe_cluster
from .columns import (
    categorical_columns,
    date_columns,
    numeric_columns,
    numeric_stats,
    profile_column,
)
from .correlation import correlation_matrix, correlations
from .crosstabs import suggest_crosstabs
from .narrative import narrate
from .temporal import temporal_profile


def build_profile(df: pd.DataFrame) -> dict:
    """Return the per-dataset profile dict (without resource-level metadata)."""
    df = df.copy()
    # Trim totally empty columns — they crash downstream analyses.
    df = df.dropna(how="all", axis=1)

    columns_profiles: list[dict] = []
    column_types: dict[str, str] = {}

    for col in df.columns:
        prof = profile_column(col, df[col])
        column_types[col] = prof["type"]

        if prof["type"] == "number":
            prof["numeric"] = numeric_stats(df[col])
        elif prof["type"] == "date":
            prof["temporal"] = temporal_profile(df[col])

        columns_profiles.append(prof)

    num_cols = numeric_columns(df, column_types)
    cat_cols = categorical_columns(df, column_types)
    date_cols = date_columns(df, column_types)

    profile: dict = {
        "shape": {
            "rows": int(df.shape[0]),
            "rows_sampled": int(df.shape[0]),
            "columns": int(df.shape[1]),
        },
        "columns": columns_profiles,
        "column_types": column_types,
        "summary_counts": {
            "numeric": len(num_cols),
            "categorical": len(cat_cols),
            "date": len(date_cols),
        },
        "correlations": correlations(df, num_cols),
        "correlation_matrix": correlation_matrix(df, num_cols),
        "cross_tabs": suggest_crosstabs(df, cat_cols),
        "clusters": maybe_cluster(df, num_cols),
    }
    profile["narrative"] = narrate(profile)
    return profile
