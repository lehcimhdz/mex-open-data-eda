"""PCA(2) + KMeans clustering when the numeric subspace is wide enough."""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.preprocessing import StandardScaler


def maybe_cluster(
    df: pd.DataFrame,
    numeric_cols: list[str],
    *,
    k: int = 4,
    sample_cap: int = 800,
) -> dict | None:
    if len(numeric_cols) < 3:
        return None
    sub = df[numeric_cols].apply(pd.to_numeric, errors="coerce").dropna()
    if sub.shape[0] < 50:
        return None

    X = StandardScaler().fit_transform(sub.values)
    proj = PCA(n_components=2, random_state=0).fit_transform(X)
    km = KMeans(n_clusters=min(k, X.shape[0]), n_init="auto", random_state=0).fit(X)
    labels = km.labels_

    idx = np.arange(X.shape[0])
    if X.shape[0] > sample_cap:
        idx = np.random.default_rng(0).choice(idx, size=sample_cap, replace=False)

    sample_points = [
        {
            "cluster": int(labels[i]),
            "x": float(proj[i, 0]),
            "y": float(proj[i, 1]),
        }
        for i in idx
    ]
    centroids = km.cluster_centers_.tolist()
    return {
        "k": int(km.n_clusters),
        "feature_columns": numeric_cols,
        "projection": "PCA(2)",
        "centroids": centroids,
        "sample_points": sample_points,
    }
