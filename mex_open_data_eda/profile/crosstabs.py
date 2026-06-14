"""Cross-tabulations for promising pairs of categorical columns."""

from __future__ import annotations

import pandas as pd
from scipy import stats as scistats


def suggest_crosstabs(
    df: pd.DataFrame,
    categorical_cols: list[str],
    max_pairs: int = 3,
    min_distinct: int = 3,
    max_distinct: int = 30,
) -> list[dict]:
    candidates = [
        c
        for c in categorical_cols
        if min_distinct <= df[c].dropna().nunique() <= max_distinct
    ]
    if len(candidates) < 2:
        return []

    scored: list[tuple[float, str, str]] = []
    for i, a in enumerate(candidates):
        for b in candidates[i + 1 :]:
            try:
                ct = pd.crosstab(df[a], df[b])
                if ct.size == 0:
                    continue
                chi2, _, _, _ = scistats.chi2_contingency(ct)
                scored.append((float(chi2), a, b))
            except Exception:
                continue

    scored.sort(reverse=True)
    out: list[dict] = []
    for chi2, a, b in scored[:max_pairs]:
        ct = pd.crosstab(df[a], df[b])
        out.append(
            {
                "x": a,
                "y": b,
                "x_labels": [str(v) for v in ct.index.tolist()],
                "y_labels": [str(v) for v in ct.columns.tolist()],
                "matrix": [[int(v) for v in row] for row in ct.values],
                "chi2": round(chi2, 2),
            }
        )
    return out
