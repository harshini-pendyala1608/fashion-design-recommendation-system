"""
Generates the SYNTHETIC sample dataset used by StyleSense.

    python -m data.generate_dataset

Outputs (committed to the repository so the app works out of the box):
  data/products.csv   ~540 fashion products with attributes
  data/baskets.csv    ~4,000 synthetic "outfit sessions" (items chosen together)

How the data is generated
-------------------------
Each product is drawn from one of six style profiles (Formal, Casual, Ethnic,
Party, Sporty, Bohemian). A profile defines which categories, colours,
occasions, seasons, materials and price ranges are typical for that style.
To make the data realistic rather than perfectly separable, every attribute
has a NOISE chance of being drawn from the global pool instead of the
profile. Outfit sessions pick one style and combine items from different
category groups (top, bottom, footwear, accessory), with occasional
off-style items mixed in.

None of this is real customer or retailer data.
"""
from __future__ import annotations

import csv
import random
from pathlib import Path

SEED = 42
NOISE = 0.22
PRODUCTS_PER_STYLE = 90
N_BASKETS = 4000

OUT = Path(__file__).resolve().parent

CATEGORY_GROUP = {
    "Shirt": "Topwear", "T-Shirt": "Topwear", "Top": "Topwear", "Hoodie": "Topwear", "Kurta": "Topwear",
    "Trousers": "Bottomwear", "Jeans": "Bottomwear", "Skirt": "Bottomwear", "Track Pants": "Bottomwear", "Palazzo": "Bottomwear",
    "Dress": "Dresses", "Maxi Dress": "Dresses", "Saree": "Dresses",
    "Blazer": "Outerwear", "Jacket": "Outerwear",
    "Loafers": "Footwear", "Sneakers": "Footwear", "Heels": "Footwear", "Sandals": "Footwear", "Juttis": "Footwear",
    "Watch": "Accessories", "Handbag": "Accessories", "Clutch": "Accessories", "Scarf": "Accessories",
    "Earrings": "Accessories", "Cap": "Accessories", "Tote Bag": "Accessories",
}

COLOURS = ["Black", "White", "Navy", "Beige", "Red", "Maroon", "Olive", "Mustard", "Pink",
           "Sky Blue", "Grey", "Emerald", "Lavender", "Brown", "Gold"]
OCCASIONS = ["Everyday", "Office", "Wedding", "Festive", "Party", "Vacation", "Gym"]
SEASONS = ["Summer", "Winter", "Monsoon", "All Season"]
MATERIALS = ["Cotton", "Denim", "Silk", "Linen", "Polyester", "Wool", "Leather", "Satin"]

STYLES = {
    "Formal": dict(
        categories={"Shirt": 3, "Trousers": 3, "Blazer": 2, "Loafers": 2, "Watch": 1},
        colours={"Navy": 3, "Black": 3, "White": 3, "Grey": 2, "Beige": 1},
        occasions={"Office": 5, "Wedding": 1, "Everyday": 1},
        seasons={"All Season": 3, "Winter": 2, "Summer": 1},
        materials={"Cotton": 2, "Wool": 2, "Linen": 1, "Leather": 1},
        price=(1500, 6500)),
    "Casual": dict(
        categories={"T-Shirt": 3, "Jeans": 3, "Sneakers": 2, "Shirt": 1, "Jacket": 1, "Handbag": 1},
        colours={"White": 3, "Sky Blue": 2, "Grey": 2, "Olive": 2, "Black": 2, "Navy": 2},
        occasions={"Everyday": 5, "Vacation": 2},
        seasons={"All Season": 3, "Summer": 2, "Monsoon": 1},
        materials={"Cotton": 4, "Denim": 3},
        price=(500, 2800)),
    "Ethnic": dict(
        categories={"Kurta": 3, "Saree": 2, "Palazzo": 2, "Juttis": 2, "Earrings": 1, "Scarf": 1},
        colours={"Maroon": 3, "Mustard": 2, "Emerald": 2, "Gold": 2, "Pink": 2, "Red": 2},
        occasions={"Festive": 4, "Wedding": 3},
        seasons={"All Season": 2, "Winter": 2, "Summer": 1},
        materials={"Silk": 3, "Cotton": 2},
        price=(1200, 8000)),
    "Party": dict(
        categories={"Dress": 3, "Skirt": 2, "Heels": 2, "Clutch": 2, "Top": 2, "Blazer": 1},
        colours={"Black": 3, "Red": 2, "Gold": 2, "Emerald": 2, "Pink": 1},
        occasions={"Party": 6, "Wedding": 1},
        seasons={"All Season": 2, "Winter": 2},
        materials={"Satin": 3, "Polyester": 2, "Silk": 1},
        price=(1500, 7500)),
    "Sporty": dict(
        categories={"Track Pants": 3, "T-Shirt": 3, "Sneakers": 3, "Hoodie": 2, "Cap": 1},
        colours={"Black": 3, "Grey": 3, "Navy": 2, "White": 2, "Red": 1},
        occasions={"Gym": 5, "Everyday": 2},
        seasons={"All Season": 3, "Summer": 2},
        materials={"Polyester": 4, "Cotton": 2},
        price=(400, 3500)),
    "Bohemian": dict(
        categories={"Maxi Dress": 3, "Skirt": 2, "Top": 2, "Sandals": 2, "Tote Bag": 1, "Scarf": 1},
        colours={"Beige": 3, "Mustard": 2, "Olive": 2, "Lavender": 2, "Brown": 2},
        occasions={"Vacation": 4, "Everyday": 3},
        seasons={"Summer": 4, "All Season": 1, "Monsoon": 1},
        materials={"Linen": 3, "Cotton": 3},
        price=(600, 3200)),
}

BRANDS = ["Aarvi", "Loom & Lane", "Urban Thread", "Kora", "Northwind", "Saffron Street", "Velvet Row", "Stride", "Indigo Fold", "Mira"]
ADJECTIVES = {
    "Formal": ["Tailored", "Classic", "Sharp", "Structured"],
    "Casual": ["Everyday", "Relaxed", "Easy", "Weekend"],
    "Ethnic": ["Handwoven", "Embroidered", "Festive", "Block-print"],
    "Party": ["Statement", "Evening", "Glam", "Sleek"],
    "Sporty": ["Active", "Performance", "Training", "Breathable"],
    "Bohemian": ["Free-spirit", "Breezy", "Boho", "Flowing"],
}


def weighted(rng: random.Random, options: dict[str, float]) -> str:
    items, weights = zip(*options.items())
    return rng.choices(items, weights=weights, k=1)[0]


def maybe_noise(rng: random.Random, value: str, pool: list[str]) -> str:
    return rng.choice(pool) if rng.random() < NOISE else value


def generate_products(rng: random.Random) -> list[dict]:
    products = []
    pid = 1
    for style, prof in STYLES.items():
        for _ in range(PRODUCTS_PER_STYLE):
            category = weighted(rng, prof["categories"])
            if rng.random() < NOISE / 2:  # a few off-style categories
                category = rng.choice(list(CATEGORY_GROUP))
            colour = maybe_noise(rng, weighted(rng, prof["colours"]), COLOURS)
            occasion = maybe_noise(rng, weighted(rng, prof["occasions"]), OCCASIONS)
            season = maybe_noise(rng, weighted(rng, prof["seasons"]), SEASONS)
            material = maybe_noise(rng, weighted(rng, prof["materials"]), MATERIALS)
            lo, hi = prof["price"]
            price = round(rng.uniform(lo, hi) / 50) * 50 - 1
            if rng.random() < NOISE / 2:
                price = round(rng.uniform(400, 8000) / 50) * 50 - 1
            adj = rng.choice(ADJECTIVES[style])
            brand = rng.choice(BRANDS)
            name = f"{adj} {colour} {material} {category}"
            description = (
                f"{adj} {category.lower()} in {colour.lower()} {material.lower()} by {brand}. "
                f"Made for {occasion.lower()} wear and suited to {season.lower().replace('all season', 'all-season')} weather."
            )
            products.append(dict(
                id=pid, name=name, brand=brand, description=description, category=category,
                category_group=CATEGORY_GROUP[category], colour=colour, style=style, occasion=occasion,
                season=season, material=material, price=price,
            ))
            pid += 1
    return products


def generate_baskets(rng: random.Random, products: list[dict]) -> list[tuple[int, int]]:
    by_style_group: dict[tuple[str, str], list[int]] = {}
    for p in products:
        by_style_group.setdefault((p["style"], p["category_group"]), []).append(p["id"])
    all_ids = [p["id"] for p in products]
    style_weights = {"Casual": 4, "Formal": 3, "Ethnic": 2, "Party": 2, "Sporty": 2, "Bohemian": 2}
    rows = []
    for basket_id in range(1, N_BASKETS + 1):
        style = weighted(rng, style_weights)
        groups = [g for (s, g) in by_style_group if s == style]
        rng.shuffle(groups)
        size = rng.choice([2, 3, 3, 4])
        chosen = []
        for g in groups[:size]:
            chosen.append(rng.choice(by_style_group[(style, g)]))
        if rng.random() < 0.15:
            chosen[rng.randrange(len(chosen))] = rng.choice(all_ids)
        for pid in dict.fromkeys(chosen):
            rows.append((basket_id, pid))
    return rows


def main() -> None:
    rng = random.Random(SEED)
    products = generate_products(rng)
    baskets = generate_baskets(rng, products)
    with open(OUT / "products.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(products[0]))
        writer.writeheader()
        writer.writerows(products)
    with open(OUT / "baskets.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["basket_id", "product_id"])
        writer.writerows(baskets)
    print(f"Wrote {len(products)} products and {N_BASKETS} baskets ({len(baskets)} basket items) to {OUT}")


if __name__ == "__main__":
    main()
