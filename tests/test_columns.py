import pandas as pd

from mex_open_data_eda.profile.columns import (
    column_type,
    histogram,
    numeric_stats,
    profile_column,
    top_values,
)


def test_column_type_numeric():
    s = pd.Series([1, 2, 3, 4, None])
    assert column_type(s) == "number"


def test_column_type_string_dates():
    s = pd.Series(["2020-01-01", "2021-02-15", "2022-03-20", "2023-10-10"])
    assert column_type(s) == "date"


def test_column_type_categorical_small_distinct():
    s = pd.Series(["A", "B", "A", "C", "B", "A"] * 20)
    assert column_type(s) == "categorical"


def test_top_values_skips_null_and_empty():
    s = pd.Series(["A", "B", "A", "", None, "B", "A"])
    tv = top_values(s, k=3)
    counts = {row["value"]: row["count"] for row in tv}
    assert counts["A"] == 3
    assert counts["B"] == 2


def test_numeric_stats_basic():
    s = pd.Series([0, 10, 20, 30, 40])
    n = numeric_stats(s)
    assert n["min"] == 0 and n["max"] == 40
    assert n["mean"] == 20
    assert len(n["histogram"]) == 12


def test_histogram_constant_series_returns_single_bin():
    import numpy as np

    out = histogram(np.array([5.0, 5.0, 5.0]))
    assert len(out) == 1 and out[0]["count"] == 3


def test_profile_column_packs_topvalues_for_strings():
    s = pd.Series(["a", "b", "a"])
    p = profile_column("x", s)
    assert p["type"] in ("categorical", "string")
    assert {tv["value"] for tv in p["top_values"]} == {"a", "b"}
