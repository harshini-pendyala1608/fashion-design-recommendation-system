def test_wishlist_add_is_idempotent_and_remove_works(customer):
    assert customer.post("/api/me/wishlist/10", json={"source": "browse"}).status_code == 201
    assert customer.post("/api/me/wishlist/10", json={"source": "browse"}).json()["already_saved"] is True
    assert [p["id"] for p in customer.get("/api/me/wishlist").json()] == [10]
    assert customer.delete("/api/me/wishlist/10").json()["removed"] is True
    assert customer.get("/api/me/wishlist").json() == []
    assert customer.post("/api/me/wishlist/999999").status_code == 404


def test_history_is_newest_first_and_deduplicated(customer):
    for pid in (3, 4, 3, 5):
        assert customer.post(f"/api/me/views/{pid}", json={"source": "browse"}).status_code == 201
    ids = [p["id"] for p in customer.get("/api/me/history").json()]
    assert ids[0] in (5,) and set(ids) == {3, 4, 5} and len(ids) == 3
    customer.delete("/api/me/history")
    assert customer.get("/api/me/history").json() == []


def test_preferences_are_validated_and_saved(customer):
    bad = customer.put("/api/me/preferences", json={"styles": ["Goth"]})
    assert bad.status_code == 422
    ok = customer.put("/api/me/preferences", json={"styles": ["Formal", "Formal"], "colours": ["Navy"], "occasions": ["Office"], "budget_max": 4000})
    assert ok.status_code == 200
    assert ok.json() == {"styles": ["Formal"], "colours": ["Navy"], "occasions": ["Office"], "budget_max": 4000}
