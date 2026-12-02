from collections import Counter


def test_anonymous_and_new_users_get_popular_items(client, customer):
    assert customer.get("/api/recommendations").json()["strategy"] == "popular"
    customer.post("/api/auth/logout")
    r = client.get("/api/recommendations").json()
    assert r["strategy"] == "popular" and len(r["items"]) == 12


def test_personalised_recommendations_follow_preferences_and_explain_themselves(customer):
    customer.put("/api/me/preferences", json={"styles": ["Sporty"], "colours": [], "occasions": ["Gym"], "budget_max": None})
    r = customer.get("/api/recommendations", params={"limit": 12}).json()
    assert r["strategy"] == "personalised"
    items = r["items"]
    assert all(i["reasons"] for i in items)
    assert sum(i["style"] == "Sporty" for i in items) >= 8
    assert max(Counter(i["category"] for i in items).values()) <= 3  # diversity rule


def test_wishlist_items_are_excluded_and_drive_pairings(client, customer, db):
    from app.models import Product
    trousers = db.query(Product).filter_by(style="Formal", category="Trousers", is_active=True).first()
    customer.post(f"/api/me/wishlist/{trousers.id}", json={"source": "browse"})
    items = customer.get("/api/recommendations", params={"limit": 24}).json()["items"]
    assert trousers.id not in {i["id"] for i in items}
    assert any("Pairs well with" in r for i in items for r in i["reasons"])


def test_similar_and_complete_the_look(client, db):
    from app.models import Product
    p = db.query(Product).filter_by(style="Formal", category="Trousers", is_active=True).first()
    similar = client.get(f"/api/products/{p.id}/similar").json()
    assert similar and p.id not in {s["id"] for s in similar}
    look = client.get(f"/api/products/{p.id}/complete-the-look").json()
    assert look and all(s["category_group"] != p.category_group for s in look)
    assert len({s["category_group"] for s in look}) == len(look)  # one item per group
    assert all("more than chance" in s["reasons"][0] for s in look)
