"""
Recommendation engine. Combines four signals and explains each recommendation:

1. Content similarity  - cosine similarity between a product's encoded attributes and the
                         user's taste vector (weighted mean of wishlist items and recent views).
2. Cluster affinity    - how much of the user's activity falls in the product's K-Means cluster.
3. Stated preferences  - styles, colours, occasions and budget saved in the user's profile.
4. Association rules   - Apriori rules whose antecedents are in the user's wishlist boost the
                         rule's consequent (complementary items: "pairs well with").
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

import numpy as np
from sklearn.preprocessing import normalize
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Interaction, Product, User, UserPreference, WishlistItem
from ml import artifacts
from ml.features import style_token, to_frame

WEIGHTS = {"content": 0.40, "cluster": 0.15, "preference": 0.25, "association": 0.20}
WISHLIST_WEIGHT, VIEW_WEIGHT = 3.0, 1.0
VIEW_WINDOW_DAYS, MAX_VIEWS = 60, 40


@dataclass
class Scored:
    product: Product
    score: float
    reasons: list[str] = field(default_factory=list)


def _active_products(db: Session) -> list[Product]:
    return list(db.scalars(select(Product).where(Product.is_active.is_(True)).order_by(Product.id)))


def _vectors(products: list[Product]) -> np.ndarray:
    encoder = artifacts.get()["cluster_encoder"]
    return normalize(encoder.transform(to_frame(products)))


def _rules_by_antecedent() -> dict[str, list[dict]]:
    """Index of single-antecedent rules: token -> [{consequent, confidence, lift}]."""
    rules = artifacts.get()["rules"]
    index: dict[str, list[dict]] = {}
    for r in rules.itertuples():
        if len(r.antecedents) == 1:
            index.setdefault(r.antecedents[0], []).append({"consequent": r.consequent, "confidence": r.confidence, "lift": r.lift})
    return index


def _token(p: Product) -> str:
    return style_token(p.style, p.category)


def user_signals(db: Session, user: User) -> dict[int, float]:
    """product_id -> interest weight from wishlist and recent views (more recent views count more)."""
    weights: Counter = Counter()
    for (pid,) in db.execute(select(WishlistItem.product_id).where(WishlistItem.user_id == user.id)):
        weights[pid] += WISHLIST_WEIGHT
    since = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=VIEW_WINDOW_DAYS)
    views = db.execute(
        select(Interaction.product_id).where(Interaction.user_id == user.id, Interaction.kind == "view", Interaction.created_at >= since)
        .order_by(Interaction.created_at.desc()).limit(MAX_VIEWS)
    ).all()
    for rank, (pid,) in enumerate(views):
        weights[pid] += VIEW_WEIGHT * (1 - rank / (2 * MAX_VIEWS))
    return dict(weights)


def _popular(db: Session, limit: int, exclude: set[int], reason: str) -> list[Scored]:
    counts = dict(db.execute(select(Interaction.product_id, func.count()).group_by(Interaction.product_id)).all())
    wl = dict(db.execute(select(WishlistItem.product_id, func.count()).group_by(WishlistItem.product_id)).all())
    products = [p for p in _active_products(db) if p.id not in exclude]
    products.sort(key=lambda p: (wl.get(p.id, 0) * 3 + counts.get(p.id, 0), -p.id), reverse=True)
    out, per_group = [], Counter()
    for p in products:
        if per_group[p.category_group] >= 3:
            continue
        per_group[p.category_group] += 1
        out.append(Scored(p, 0.0, [reason]))
        if len(out) == limit:
            break
    return out


def recommend_for_user(db: Session, user: User | None, limit: int = 12) -> dict:
    if user is None:
        return {"strategy": "popular", "items": _popular(db, limit, set(), "Popular with StyleSense shoppers")}

    prefs: UserPreference | None = db.get(UserPreference, user.id)
    signals = user_signals(db, user)
    wishlisted = {pid for (pid,) in db.execute(select(WishlistItem.product_id).where(WishlistItem.user_id == user.id))}
    has_prefs = bool(prefs and (prefs.styles or prefs.colours or prefs.occasions or prefs.budget_max))
    if not signals and not has_prefs:
        return {"strategy": "popular", "items": _popular(db, limit, wishlisted, "Popular with StyleSense shoppers. Save your style preferences for personalised picks")}

    products = _active_products(db)
    index = {p.id: i for i, p in enumerate(products)}
    X = _vectors(products)
    names = artifacts.cluster_names()

    # 1. content similarity to the user's taste vector
    content = np.zeros(len(products))
    if signals:
        idx = [index[pid] for pid in signals if pid in index]
        w = np.array([signals[products[i].id] for i in idx])
        taste = (X[idx] * w[:, None]).sum(axis=0)
        taste /= np.linalg.norm(taste) or 1.0
        content = np.clip(X @ taste, 0, 1)

    # 2. cluster affinity
    cluster_weight: Counter = Counter()
    for pid, w in signals.items():
        if pid in index and products[index[pid]].cluster_id is not None:
            cluster_weight[products[index[pid]].cluster_id] += w
    total_cluster = sum(cluster_weight.values()) or 1.0
    top_cluster = cluster_weight.most_common(1)[0][0] if cluster_weight else None

    # 3. association rules from wishlist items -> complementary tokens
    rule_index = _rules_by_antecedent()
    boosts: dict[str, tuple[float, str, dict]] = {}
    for pid in wishlisted:
        if pid not in index:
            continue
        anchor = products[index[pid]]
        for rule in rule_index.get(_token(anchor), []):
            strength = min(rule["lift"] / 5.0, 1.0)
            if rule["consequent"] not in boosts or strength > boosts[rule["consequent"]][0]:
                boosts[rule["consequent"]] = (strength, anchor.name, rule)

    scored: list[Scored] = []
    for i, p in enumerate(products):
        if p.id in wishlisted:
            continue
        reasons, pref_score, pref_parts = [], 0.0, 0
        if prefs:
            matched = []
            if prefs.styles:
                pref_parts += 1
                if p.style in prefs.styles:
                    pref_score += 1; matched.append(f"your {p.style.lower()} style")
            if prefs.colours:
                pref_parts += 1
                if p.colour in prefs.colours:
                    pref_score += 1; matched.append(f"your favourite colour ({p.colour.lower()})")
            if prefs.occasions:
                pref_parts += 1
                if p.occasion in prefs.occasions:
                    pref_score += 1; matched.append(f"{p.occasion.lower()} occasions you shop for")
            if prefs.budget_max:
                pref_parts += 1
                if float(p.price) <= prefs.budget_max:
                    pref_score += 1
                else:
                    pref_score -= 1  # over budget is penalised
            if matched:
                reasons.append("Matches " + " and ".join(matched))
        pref_score = pref_score / pref_parts if pref_parts else 0.0

        cluster_aff = cluster_weight.get(p.cluster_id, 0) / total_cluster
        assoc = 0.0
        token = _token(p)
        if token in boosts:
            assoc, anchor_name, rule = boosts[token]
            reasons.append(f"Pairs well with \"{anchor_name}\" in your wishlist (chosen together {rule['lift']:.1f}x more often than chance)")
        if content[i] >= 0.55 and signals:
            reasons.append("Similar to items you have saved or viewed")
        if p.cluster_id is not None and p.cluster_id == top_cluster and cluster_aff >= 0.25:
            reasons.append(f"From the \"{names.get(p.cluster_id, 'style')}\" group you browse most")

        score = (WEIGHTS["content"] * content[i] + WEIGHTS["cluster"] * cluster_aff
                 + WEIGHTS["preference"] * pref_score + WEIGHTS["association"] * assoc)
        if signals and p.id in signals:
            score *= 0.6  # already seen: show fresher items first
        if not reasons:
            reasons.append("Close to your overall taste profile")
        scored.append(Scored(p, round(float(score), 4), reasons))

    scored.sort(key=lambda s: s.score, reverse=True)
    picked, per_category = [], Counter()
    for s in scored:  # diversity: at most 3 of any one category
        if per_category[s.product.category] >= 3:
            continue
        per_category[s.product.category] += 1
        picked.append(s)
        if len(picked) == limit:
            break
    return {"strategy": "personalised", "items": picked}


def similar_products(db: Session, product: Product, limit: int = 8) -> list[Scored]:
    products = [p for p in _active_products(db) if p.id != product.id]
    if not products:
        return []
    X = _vectors(products + [product])
    sims = X[:-1] @ X[-1]
    names = artifacts.cluster_names()
    out = []
    for i in np.argsort(-sims):
        p = products[i]
        same_cluster = p.cluster_id is not None and p.cluster_id == product.cluster_id
        score = float(sims[i]) + (0.15 if same_cluster else 0)
        reasons = []
        if same_cluster:
            reasons.append(f"Same style group: {names.get(p.cluster_id, 'similar items')}")
        shared = [a for a in ("category", "colour", "occasion", "material") if getattr(p, a) == getattr(product, a)]
        if shared:
            reasons.append("Same " + ", ".join(shared))
        out.append(Scored(p, round(score, 4), reasons or ["Similar attributes"]))
    out.sort(key=lambda s: s.score, reverse=True)
    return out[:limit]


def complete_the_look(db: Session, product: Product, limit: int = 4) -> list[Scored]:
    """For each Apriori rule 'this kind of item -> other kind', pick the closest matching product."""
    rules = _rules_by_antecedent().get(_token(product), [])
    if not rules:
        return []
    products = [p for p in _active_products(db) if p.id != product.id and p.category_group != product.category_group]
    if not products:
        return []
    X = _vectors(products + [product])
    sims = X[:-1] @ X[-1]
    by_token: dict[str, list[int]] = {}
    for i, p in enumerate(products):
        by_token.setdefault(_token(p), []).append(i)
    out, used_groups = [], set()
    for rule in sorted(rules, key=lambda r: r["lift"], reverse=True):
        candidates = by_token.get(rule["consequent"], [])
        if not candidates:
            continue
        best = max(candidates, key=lambda i: sims[i])
        p = products[best]
        if p.category_group in used_groups:
            continue
        used_groups.add(p.category_group)
        reason = (f"Outfits with {_token(product).lower()} include {rule['consequent'].lower()} "
                  f"{rule['confidence'] * 100:.0f}% of the time ({rule['lift']:.1f}x more than chance)")
        out.append(Scored(p, round(float(rule["lift"]), 3), [reason]))
        if len(out) == limit:
            break
    return out
