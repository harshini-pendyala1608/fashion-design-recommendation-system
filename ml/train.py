"""
Reproducible training pipeline.

    python -m ml.train

1. Loads active products and baskets from MySQL (synthetic sessions + every user's wishlist as a basket).
2. Fits K-Means clusters, the style classifier and Apriori rules.
3. Saves one versioned bundle (ml/artifacts/model_bundle.joblib) and a metrics.json report.
4. Writes each product's cluster id back to the products table.
"""
from __future__ import annotations

import json
import time
from datetime import datetime, timezone

import joblib
import pandas as pd
from sqlalchemy import text

from app.config import settings
from app.db import engine
from ml.association import basket_transactions, mine_rules
from ml.classification import train_style_classifier
from ml.clustering import fit_clusters

BUNDLE = "model_bundle.joblib"
METRICS = "metrics.json"


def load_training_data() -> tuple[pd.DataFrame, pd.DataFrame]:
    with engine.connect() as conn:
        products = pd.read_sql(
            text("SELECT id, category, category_group, colour, style, occasion, season, material, price FROM products WHERE is_active = TRUE"),
            conn,
        )
        synthetic = pd.read_sql(text("SELECT basket_id, product_id FROM basket_items"), conn)
        wishlists = pd.read_sql(text("SELECT user_id, product_id FROM wishlist_items"), conn)
    products["price"] = products["price"].astype(float)
    # Each wishlist counts as one basket; offset ids so they never collide with stored baskets.
    offset = int(synthetic["basket_id"].max() or 0) + 1 if len(synthetic) else 1
    wishlists = wishlists.assign(basket_id=wishlists["user_id"] + offset)[["basket_id", "product_id"]]
    baskets = pd.concat([synthetic, wishlists], ignore_index=True)
    return products, baskets


def run(verbose: bool = True) -> dict:
    started = time.perf_counter()
    products, baskets = load_training_data()
    if len(products) < 50:
        raise RuntimeError("At least 50 active products are needed to train the models.")

    clusters = fit_clusters(products)
    classifier = train_style_classifier(products)
    transactions = basket_transactions(baskets, products)
    rules = mine_rules(transactions)

    version = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    metrics = {
        "version": version,
        "trained_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "data": {"products": int(len(products)), "baskets": int(len(transactions))},
        "clustering": {
            "algorithm": "K-Means (k chosen by silhouette score)",
            "k": clusters.k,
            "silhouette_by_k": clusters.silhouette_by_k,
            "silhouette": clusters.silhouette_by_k[clusters.k],
            "adjusted_rand_vs_style": clusters.adjusted_rand_vs_style,
            "clusters": clusters.profiles,
        },
        "classification": {**classifier.metrics, "cv_macro_f1": classifier.cv_macro_f1},
        "association": {
            "algorithm": "Apriori",
            "min_support": 0.01,
            "min_confidence": 0.25,
            "rule_count": int(len(rules)),
            "top_rules": [
                {"antecedents": r.antecedents, "consequent": r.consequent, "support": round(r.support, 4),
                 "confidence": round(r.confidence, 4), "lift": round(r.lift, 3)}
                for r in rules.head(25).itertuples()
            ],
        },
        "duration_seconds": None,
    }

    settings.artifacts_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump(
        {
            "version": version,
            "cluster_encoder": clusters.encoder,
            "kmeans": clusters.model,
            "cluster_profiles": clusters.profiles,
            "style_model": classifier.model,
            "rules": rules,
        },
        settings.artifacts_dir / BUNDLE,
    )

    with engine.begin() as conn:
        conn.execute(text("UPDATE products SET cluster_id = NULL"))
        for pid, label in zip(products["id"], clusters.labels):
            conn.execute(text("UPDATE products SET cluster_id = :c WHERE id = :id"), {"c": int(label), "id": int(pid)})

    metrics["duration_seconds"] = round(time.perf_counter() - started, 2)
    (settings.artifacts_dir / METRICS).write_text(json.dumps(metrics, indent=2), encoding="utf-8")

    from ml import artifacts
    artifacts.reload()

    if verbose:
        c, m, a = metrics["clustering"], metrics["classification"], metrics["association"]
        print(f"Clustering:     k={c['k']}  silhouette={c['silhouette']}  ARI vs hidden style={c['adjusted_rand_vs_style']}")
        print(f"Classification: {m['model']}  test accuracy={m['accuracy']}  macro F1={m['macro_f1']}  (majority baseline {m['baseline_accuracy']})")
        print(f"Association:    {a['rule_count']} rules from {metrics['data']['baskets']} baskets")
        print(f"Saved to {settings.artifacts_dir} in {metrics['duration_seconds']}s")
    return metrics


if __name__ == "__main__":
    run()
