"""Per-column profiling: type inference, null %, distinct, top values."""

from __future__ import annotations

import re
from typing import Any

import numpy as np
import pandas as pd

ColumnType = str  # "number" | "string" | "date" | "bool" | "categorical" | "empty"

_ISO_DATE_RE = re.compile(r"^\d{4}-\d{1,2}-\d{1,2}")
_NUM_RE = re.compile(r"^-?\d+(\.\d+)?$")


def _strip_str(v: Any) -> Any:
    if isinstance(v, str):
        s = v.strip()
        return None if s == "" else s
    return v


def column_type(series: pd.Series) -> ColumnType:
    s = series.dropna()
    if s.empty:
        return "empty"

    n = len(s)
    sample = s.iloc[: min(n, 2000)]
    str_sample = sample.astype(str)

    if pd.api.types.is_bool_dtype(s):
        return "bool"
    if pd.api.types.is_numeric_dtype(s):
        return "number"
    if pd.api.types.is_datetime64_any_dtype(s):
        return "date"

    # Heuristics on string-looking content
    dates = str_sample.apply(lambda v: bool(_ISO_DATE_RE.match(v))).sum()
    if dates / len(sample) >= 0.7:
        return "date"

    numbers = str_sample.apply(lambda v: bool(_NUM_RE.match(v))).sum()
    if numbers / len(sample) >= 0.85:
        return "number"

    bools = str_sample.str.lower().isin(["true", "false", "0", "1"]).sum()
    if bools / len(sample) >= 0.9:
        return "bool"

    distinct = s.nunique()
    if 1 < distinct <= 30 and distinct <= 0.5 * n:
        return "categorical"
    return "string"


def top_values(series: pd.Series, k: int = 20) -> list[dict]:
    cleaned = series.map(_strip_str).dropna()
    if cleaned.empty:
        return []
    counts = cleaned.astype(str).value_counts().head(k)
    return [{"value": str(idx), "count": int(c)} for idx, c in counts.items()]


def profile_column(name: str, series: pd.Series) -> dict:
    total = len(series)
    nn = series.dropna()
    non_null = int(nn.shape[0])
    null_pct = round((1 - non_null / total) * 100, 2) if total else 0.0
    ctype = column_type(series)

    distinct = int(nn.nunique()) if non_null else 0
    out: dict = {
        "name": name,
        "type": ctype,
        "non_null": non_null,
        "null_pct": null_pct,
        "distinct": distinct,
        "top_values": [],
    }
    if ctype in ("string", "categorical", "bool"):
        out["top_values"] = top_values(series, k=20)
    return out


def numeric_column(series: pd.Series) -> pd.Series:
    """Coerce a series to numeric values (NaN on failure), used for profiling."""
    return pd.to_numeric(series, errors="coerce")


def numeric_columns(df: pd.DataFrame, types: dict[str, str]) -> list[str]:
    return [c for c, t in types.items() if t == "number"]


def categorical_columns(df: pd.DataFrame, types: dict[str, str]) -> list[str]:
    return [c for c, t in types.items() if t in ("categorical", "string", "bool")]


def date_columns(df: pd.DataFrame, types: dict[str, str]) -> list[str]:
    return [c for c, t in types.items() if t == "date"]


def histogram(values: np.ndarray, bins: int = 12) -> list[dict]:
    finite = values[np.isfinite(values)]
    if finite.size == 0:
        return []
    lo, hi = float(finite.min()), float(finite.max())
    if lo == hi:
        return [{"bin": f"{lo:g}", "count": int(finite.size)}]
    edges = np.linspace(lo, hi, bins + 1)
    counts, _ = np.histogram(finite, bins=edges)
    return [
        {
            "bin": f"{edges[i]:.2f}–{edges[i + 1]:.2f}",
            "count": int(counts[i]),
        }
        for i in range(bins)
    ]


def numeric_stats(series: pd.Series) -> dict:
    arr = numeric_column(series).to_numpy()
    finite = arr[np.isfinite(arr)]
    if finite.size == 0:
        return {}
    return {
        "min": float(finite.min()),
        "max": float(finite.max()),
        "mean": float(np.mean(finite)),
        "median": float(np.median(finite)),
        "std": float(np.std(finite)),
        "p95": float(np.quantile(finite, 0.95)),
        "histogram": histogram(finite),
    }
