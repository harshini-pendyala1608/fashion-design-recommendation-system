import pandas as pd
import pytest

from app.config import ROOT
from ml.association import basket_transactions, mine_rules
from ml.classification import predict_style, train_style_classifier
from ml.clustering import fit_clusters


@pytest.fixture(scope="module")
def products():
    return pd.read_csv(ROOT / "data" / "products.csv")


def test_kmeans_picks_k_with_best_silhouette(products):
    res = fit_clusters(products, k_range=range(4, 8))
    assert res.k == max(res.silhouette_by_k, key=res.silhouette_by_k.get)
    assert len(res.labels) == len(products) and set(res.labels) == set(range(res.k))
    assert sum(p["size"] for p in res.profiles) == len(products)


def test_style_classifier_beats_baseline_on_held_out_data(products):
    res = train_style_classifier(products)
    m = res.metrics
    assert m["test_size"] + m["train_size"] == len(products)
    assert m["accuracy"] > m["baseline_accuracy"] + 0.3
    assert set(m["labels"]) == set(products["style"].unique())
    assert sum(map(sum, m["confusion_matrix"])) == m["test_size"]
    pred = predict_style(res.model, {"category": "Saree", "colour": "Maroon", "occasion": "Wedding", "season": "Winter", "material": "Silk", "price": 5000})
    assert pred["style"] == "Ethnic"
    assert abs(sum(p["probability"] for p in pred["probabilities"]) - 1) < 0.01


def test_apriori_rules_are_valid(products):
    baskets = pd.read_csv(ROOT / "data" / "baskets.csv")
    rules = mine_rules(basket_transactions(baskets, products), min_support=0.01, min_confidence=0.25)
    assert len(rules) > 0
    assert (rules["lift"] > 1).all()
    assert rules["confidence"].between(0.25, 1).all()
    assert rules["consequent"].map(lambda c: isinstance(c, str)).all()
    assert all(r.consequent not in r.antecedents for r in rules.itertuples())


def test_training_pipeline_writes_metrics_and_cluster_ids(database, db):
    from app.models import Product
    assert database["classification"]["accuracy"] > 0.5
    assert database["association"]["rule_count"] > 0
    assert db.query(Product).filter(Product.is_active.is_(True), Product.cluster_id.is_(None)).count() == 0
