import numpy as np
import pandas as pd

from mex_open_data_eda.profile.correlation import correlation_matrix, correlations


def test_identity_pair_has_r1():
    df = pd.DataFrame({"x": range(100), "y": range(100)})
    out = correlations(df, ["x", "y"], min_abs=0.3)
    assert out and out[0]["r"] >= 0.99


def test_uncorrelated_dropped():
    rng = np.random.default_rng(0)
    df = pd.DataFrame({"x": rng.normal(size=200), "y": rng.normal(size=200)})
    out = correlations(df, ["x", "y"], min_abs=0.5)
    assert out == []


def test_matrix_has_square_shape():
    df = pd.DataFrame({"a": [1, 2, 3], "b": [3, 2, 1]})
    m = correlation_matrix(df, ["a", "b"])
    assert m["columns"] == ["a", "b"]
    assert len(m["matrix"]) == 2 and len(m["matrix"][0]) == 2


def test_correlation_skips_when_too_short():
    df = pd.DataFrame({"a": [1, 2, 3], "b": [3, 2, 1]})
    out = correlations(df, ["a", "b"], min_abs=0.3)
    assert out == []  # < 30 rows
