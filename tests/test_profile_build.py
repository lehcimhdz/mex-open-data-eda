import pandas as pd

from mex_open_data_eda.profile import build_profile


def test_build_profile_minimal():
    df = pd.DataFrame({
        "x": list(range(100)),
        "y": list(range(100, 200)),
        "tipo": ["A", "B"] * 50,
    })
    p = build_profile(df)
    assert p["shape"]["rows"] == 100
    assert p["shape"]["columns"] == 3
    types = {c["name"]: c["type"] for c in p["columns"]}
    assert types["x"] == "number"
    assert types["tipo"] in ("categorical", "string")
    assert "narrative" in p
    assert isinstance(p["correlations"], list)
