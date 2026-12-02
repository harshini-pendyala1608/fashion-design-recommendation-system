import xml.etree.ElementTree as ET


def test_filters_combine_and_every_result_matches(client):
    r = client.get("/api/products", params={"style": ["Ethnic", "Party"], "max_price": 3000, "page_size": 100}).json()
    assert r["total"] > 0
    assert all(p["style"] in ("Ethnic", "Party") and p["price"] <= 3000 for p in r["items"])


def test_facet_counts_match_filtered_totals(client):
    base = client.get("/api/products", params={"occasion": ["Office"]}).json()
    for facet in base["facets"]["style"]:
        n = client.get("/api/products", params={"occasion": ["Office"], "style": [facet["value"]]}).json()["total"]
        assert n == facet["count"]


def test_search_sort_and_pagination(client):
    r = client.get("/api/products", params={"q": "Kurta", "sort": "price_asc", "page_size": 5}).json()
    prices = [p["price"] for p in r["items"]]
    assert prices == sorted(prices)
    assert all("Kurta" in p["name"] or "kurta" in (p["description"] or "").lower() for p in r["items"])
    page2 = client.get("/api/products", params={"q": "Kurta", "sort": "price_asc", "page_size": 5, "page": 2}).json()
    assert {p["id"] for p in r["items"]}.isdisjoint({p["id"] for p in page2["items"]})


def test_invalid_query_parameters_are_rejected(client):
    assert client.get("/api/products", params={"sort": "drop table"}).status_code == 422
    assert client.get("/api/products", params={"page": 0}).status_code == 422


def test_product_detail_image_and_404(client):
    p = client.get("/api/products/1").json()
    assert p["image"] == "/api/products/1/image.svg"
    svg = client.get(p["image"])
    assert svg.headers["content-type"].startswith("image/svg+xml")
    ET.fromstring(svg.text)  # valid XML
    assert client.get("/api/products/999999").status_code == 404


def test_meta_and_collections(client):
    meta = client.get("/api/meta").json()
    assert "Ethnic" in meta["styles"] and len(meta["clusters"]) >= 2
    cols = client.get("/api/collections").json()
    assert cols and all(c["products"] for c in cols)
    assert all(p["cluster_id"] == c["id"] for c in cols for p in c["products"])
