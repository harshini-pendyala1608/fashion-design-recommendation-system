NEW = {"name": "Test Silk Saree", "brand": "Testbrand", "category": "Saree", "colour": "Maroon",
       "occasion": "Wedding", "season": "Winter", "material": "Silk", "price": 4999}


def test_create_without_style_uses_classifier(admin):
    r = admin.post("/api/admin/products", json=NEW)
    assert r.status_code == 201
    body = r.json()
    assert body["style"] == "Ethnic" and body["predicted_style"]["style"] == "Ethnic"
    assert body["category_group"] == "Dresses"


def test_product_validation(admin):
    for change in ({"colour": "Purple"}, {"price": -5}, {"category": "Spacesuit"}, {"image_url": "http://insecure.example/x.jpg"}, {"name": ""}):
        assert admin.post("/api/admin/products", json={**NEW, **change}).status_code == 422, change


def test_update_deactivate_and_restore(admin, client):
    pid = admin.post("/api/admin/products", json={**NEW, "style": "Party"}).json()["id"]
    assert admin.put(f"/api/admin/products/{pid}", json={**NEW, "style": "Party", "price": 3999}).json()["price"] == 3999
    admin.delete(f"/api/admin/products/{pid}")
    assert client.get(f"/api/products/{pid}").status_code == 404
    admin.post(f"/api/admin/products/{pid}/restore")
    assert client.get(f"/api/products/{pid}").status_code == 200


def test_predict_style_endpoint(admin):
    r = admin.post("/api/admin/ml/predict-style", json={k: NEW[k] for k in ("category", "colour", "occasion", "season", "material", "price")})
    assert r.status_code == 200 and r.json()["style"] == "Ethnic"


def test_retrain_and_metrics(admin):
    r = admin.post("/api/admin/ml/retrain")
    assert r.status_code == 200
    m = admin.get("/api/admin/ml/metrics").json()
    assert m["version"] == r.json()["version"]
    assert {"clustering", "classification", "association"} <= set(m)


def test_analytics_counts_recommendation_sourced_activity(client, admin):
    admin.post("/api/auth/logout")
    client.post("/api/auth/register", json={"full_name": "Analytics User", "email": "analytics@test.dev", "password": "Passw0rd1"})
    client.post("/api/me/views/20", json={"source": "for_you"})
    client.post("/api/me/views/21", json={"source": "browse"})
    client.post("/api/auth/logout")
    client.post("/api/auth/login", json={"email": "admin@stylesense.dev", "password": "Admin@12345"})
    a = client.get("/api/admin/analytics").json()
    assert a["views_by_source"].get("for_you", 0) >= 1
    assert 0 < a["recommendation_share_of_views"] < 1
