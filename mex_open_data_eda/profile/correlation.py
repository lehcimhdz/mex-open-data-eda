"""Pearson correlation matrix over numeric columns."""

from __future__ import annotations

import numpy as np
import pandas as pd


def correlations(df: pd.DataFrame, numeric_cols: list[str], min_abs: float = 0.3) -> list[dict]:
    if len(numeric_cols) < 2:
        return []
    sub = df[numeric_cols].apply(pd.to_numeric, errors="coerce")
    if sub.shape[0] < 30:
        return []
    corr = sub.corr(method="pearson", min_periods=30)
    out: list[dict] = []
    cols = list(corr.columns)
    for i, a in enumerate(cols):
        for b in cols[i + 1 :]:
            r = corr.loc[a, b]
            if pd.isna(r):
                continue
            if abs(r) < min_abs:
                continue
            out.append({"a": a, "b": b, "r": round(float(r), 3)})
    out.sort(key=lambda d: abs(d["r"]), reverse=True)
    return out


def correlation_matrix(df: pd.DataFrame, numeric_cols: list[str]) -> dict:
    """Full matrix for the heatmap."""
    if not numeric_cols:
        return {"columns": [], "matrix": []}
    sub = df[numeric_cols].apply(pd.to_numeric, errors="coerce")
    corr = sub.corr(method="pearson", min_periods=10)
    cols = list(corr.columns)
    matrix = [
        [round(float(corr.loc[a, b]), 3) if not np.isnan(corr.loc[a, b]) else 0.0 for b in cols]
        for a in cols
    ]
    return {"columns": cols, "matrix": matrix}
