"""K-Means clustering of products into style groups (unsupervised: the style label is NOT used)."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score, silhouette_score

from ml.features import make_encoder


@dataclass
class ClusterResult:
    encoder: object
    model: KMeans
    labels: np.ndarray
    k: int
    silhouette_by_k: dict[int, float]
    profiles: list[dict]
    adjusted_rand_vs_style: float


def _profile(df: pd.DataFrame, labels: np.ndarray, cluster: int) -> dict:
    """Describes a cluster by the attribute values that are most over-represented in it."""
    members = df[labels == cluster]
    highlights = []
    for col in ["occasion", "category_group", "material", "colour", "season"]:
        overall = df[col].value_counts(normalize=True)
        inside = members[col].value_counts(normalize=True)
        top = inside.index[0]
        lift = inside.iloc[0] / overall[top]
        highlights.append((lift, col, top, float(inside.iloc[0])))
    highlights.sort(reverse=True)
    name_parts = [h[2] for h in highlights[:2]]
    return {
        "id": int(cluster),
        "name": " · ".join(name_parts),
        "size": int(len(members)),
        "avg_price": round(float(members["price"].mean()), 0),
        "top_categories": members["category"].value_counts().head(3).index.tolist(),
        "top_colours": members["colour"].value_counts().head(3).index.tolist(),
        "dominant_style": members["style"].value_counts().index[0] if "style" in members else None,
        "highlights": [{"attribute": h[1], "value": h[2], "share": round(h[3], 2), "lift": round(h[0], 2)} for h in highlights[:3]],
    }


def fit_clusters(df: pd.DataFrame, k_range=range(6, 13), random_state: int = 42) -> ClusterResult:
    """Fits K-Means for each k in k_range and keeps the k with the best silhouette score."""
    encoder = make_encoder()
    X = encoder.fit_transform(df)
    scores: dict[int, float] = {}
    best = None
    for k in k_range:
        model = KMeans(n_clusters=k, n_init=10, random_state=random_state)
        labels = model.fit_predict(X)
        score = float(silhouette_score(X, labels, random_state=random_state))
        scores[k] = round(score, 4)
        if best is None or score > best[0]:
            best = (score, k, model, labels)
    _, k, model, labels = best
    profiles = [_profile(df, labels, c) for c in range(k)]
    ari = adjusted_rand_score(df["style"], labels) if "style" in df else float("nan")
    return ClusterResult(encoder, model, labels, k, scores, profiles, round(float(ari), 4))
