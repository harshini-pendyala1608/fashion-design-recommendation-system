"""Supervised style classifier: predicts a product's style (Formal, Casual, ...) from its attributes."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split
from sklearn.pipeline import Pipeline

from ml.features import FEATURES, make_encoder


@dataclass
class ClassifierResult:
    model: Pipeline  # refit on all data for serving
    chosen: str
    cv_macro_f1: dict[str, float]
    metrics: dict


def _candidates(random_state: int) -> dict[str, Pipeline]:
    return {
        "Logistic Regression": Pipeline([("enc", make_encoder()), ("clf", LogisticRegression(max_iter=3000))]),
        "Random Forest": Pipeline([("enc", make_encoder()), ("clf", RandomForestClassifier(n_estimators=300, min_samples_leaf=2, random_state=random_state, n_jobs=-1))]),
    }


def train_style_classifier(df: pd.DataFrame, random_state: int = 42) -> ClassifierResult:
    """
    1. Hold out 25% of products as a test set (stratified by style).
    2. Compare candidate models with 5-fold cross-validation on the training set (macro F1).
    3. Evaluate the chosen model once on the untouched test set and report those numbers.
    4. Refit the chosen model on all products for use in the app.
    """
    X, y = df[FEATURES], df["style"]
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.25, stratify=y, random_state=random_state)

    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=random_state)
    cv_scores = {}
    for name, pipe in _candidates(random_state).items():
        cv_scores[name] = round(float(cross_val_score(pipe, X_train, y_train, cv=cv, scoring="f1_macro").mean()), 4)
    chosen = max(cv_scores, key=cv_scores.get)

    model = _candidates(random_state)[chosen].fit(X_train, y_train)
    pred = model.predict(X_test)
    labels = sorted(y.unique())
    report = classification_report(y_test, pred, labels=labels, output_dict=True, zero_division=0)
    metrics = {
        "model": chosen,
        "train_size": int(len(X_train)),
        "test_size": int(len(X_test)),
        "accuracy": round(float(accuracy_score(y_test, pred)), 4),
        "macro_f1": round(float(f1_score(y_test, pred, average="macro")), 4),
        "baseline_accuracy": round(float((y_test == y_train.value_counts().idxmax()).mean()), 4),
        "labels": labels,
        "confusion_matrix": confusion_matrix(y_test, pred, labels=labels).tolist(),
        "per_class": {
            lbl: {k: round(float(report[lbl][k]), 4) for k in ("precision", "recall", "f1-score", "support")}
            for lbl in labels
        },
    }

    final = _candidates(random_state)[chosen].fit(X, y)
    if chosen == "Random Forest":
        names = final.named_steps["enc"].get_feature_names_out()
        importances = final.named_steps["clf"].feature_importances_
        top = np.argsort(importances)[::-1][:10]
        metrics["top_features"] = [{"feature": names[i].split("__", 1)[-1], "importance": round(float(importances[i]), 4)} for i in top]
    return ClassifierResult(final, chosen, cv_scores, metrics)


def predict_style(model: Pipeline, attributes: dict) -> dict:
    frame = pd.DataFrame([{k: attributes[k] for k in FEATURES}])
    frame["price"] = frame["price"].astype(float)
    proba = model.predict_proba(frame)[0]
    classes = list(model.classes_)
    ranked = sorted(zip(classes, proba), key=lambda t: t[1], reverse=True)
    return {"style": ranked[0][0], "confidence": round(float(ranked[0][1]), 3),
            "probabilities": [{"style": c, "probability": round(float(p), 3)} for c, p in ranked]}
