"""Shared feature engineering for every model, so training and serving encode products identically."""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, OneHotEncoder, StandardScaler

CATEGORICAL = ["category", "colour", "occasion", "season", "material"]
NUMERIC = ["price"]
FEATURES = CATEGORICAL + NUMERIC


def make_encoder() -> ColumnTransformer:
    """One-hot encode categorical attributes; log-transform and standardise price."""
    return ColumnTransformer(
        [
            ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), CATEGORICAL),
            ("num", Pipeline([("log", FunctionTransformer(np.log1p)), ("scale", StandardScaler())]), NUMERIC),
        ]
    )


def to_frame(products) -> pd.DataFrame:
    """Accepts ORM objects or dicts and returns a DataFrame with the model feature columns."""
    rows = []
    for p in products:
        get = p.get if isinstance(p, dict) else (lambda k, _p=p: getattr(_p, k))
        rows.append({**{c: get(c) for c in CATEGORICAL}, "price": float(get("price"))})
    return pd.DataFrame(rows, columns=FEATURES)


def style_token(style: str, category: str) -> str:
    """Item token used for association rules, e.g. 'Formal Blazer'."""
    return f"{style} {category}"
