"""Apriori association rule mining over outfit baskets (which kinds of items are chosen together)."""
from __future__ import annotations

import pandas as pd
from mlxtend.frequent_patterns import apriori, association_rules
from mlxtend.preprocessing import TransactionEncoder

from ml.features import style_token


def basket_transactions(basket_items: pd.DataFrame, products: pd.DataFrame) -> list[list[str]]:
    """Turns (basket_id, product_id) rows into lists of item tokens like 'Formal Blazer'."""
    tokens = products.set_index("id").apply(lambda p: style_token(p["style"], p["category"]), axis=1)
    merged = basket_items.join(tokens.rename("token"), on="product_id").dropna(subset=["token"])
    return [sorted(set(group)) for _, group in merged.groupby("basket_id")["token"] if len(set(group)) > 1]


def mine_rules(transactions: list[list[str]], min_support: float = 0.01, min_confidence: float = 0.25) -> pd.DataFrame:
    """
    Frequent itemsets with Apriori, then rules filtered by confidence and lift > 1.
    Only rules with a single consequent are kept, because each one maps to one product to recommend.
    """
    te = TransactionEncoder()
    onehot = pd.DataFrame(te.fit(transactions).transform(transactions), columns=te.columns_)
    itemsets = apriori(onehot, min_support=min_support, use_colnames=True)
    if itemsets.empty:
        return pd.DataFrame(columns=["antecedents", "consequent", "support", "confidence", "lift"])
    rules = association_rules(itemsets, num_itemsets=len(onehot), metric="confidence", min_threshold=min_confidence)
    rules = rules[(rules["lift"] > 1) & (rules["consequents"].apply(len) == 1)].copy()
    rules["antecedents"] = rules["antecedents"].apply(lambda s: sorted(s))
    rules["consequent"] = rules["consequents"].apply(lambda s: next(iter(s)))
    rules = rules[["antecedents", "consequent", "support", "confidence", "lift"]]
    return rules.sort_values(["lift", "confidence"], ascending=False).reset_index(drop=True)
