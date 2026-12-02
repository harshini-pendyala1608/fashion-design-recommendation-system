"""
Creates the database, (re)creates all tables, loads the sample dataset and demo accounts, then trains the models.

    python -m scripts.setup_db            # full setup
    python -m scripts.setup_db --no-train # skip model training

WARNING: drops and recreates all StyleSense tables.
"""
from __future__ import annotations

import csv
import os
import sys
from datetime import timedelta

import pymysql

from app.config import ROOT, settings

DATA = ROOT / "data"


def create_database() -> None:
    if not settings.db_name.replace("_", "").isalnum():
        raise SystemExit("DB_NAME may only contain letters, digits and underscores.")
    conn = pymysql.connect(host=settings.db_host, port=settings.db_port, user=settings.db_user, password=settings.db_password)
    try:
        with conn.cursor() as cur:
            cur.execute(f"CREATE DATABASE IF NOT EXISTS `{settings.db_name}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
    finally:
        conn.close()


def reset_tables() -> None:
    from app import models  # noqa: F401  (registers tables)
    from app.db import Base, engine
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)


def load_sample_data(with_demo_users: bool = True) -> dict:
    from app.db import SessionLocal
    from app.models import Basket, BasketItem, Interaction, Product, User, UserPreference, WishlistItem, utcnow
    from app.security import hash_password

    db = SessionLocal()
    try:
        with open(DATA / "products.csv", encoding="utf-8") as f:
            products = [Product(**{**row, "id": int(row["id"]), "price": float(row["price"])}) for row in csv.DictReader(f)]
        db.add_all(products)
        db.flush()

        with open(DATA / "baskets.csv", encoding="utf-8") as f:
            rows = [(int(r["basket_id"]), int(r["product_id"])) for r in csv.DictReader(f)]
        db.add_all(Basket(id=b, source="synthetic") for b in sorted({b for b, _ in rows}))
        db.flush()
        db.add_all(BasketItem(basket_id=b, product_id=p) for b, p in rows)

        summary = {"products": len(products), "baskets": len({b for b, _ in rows})}
        if with_demo_users:
            admin = User(email="admin@stylesense.dev", full_name="Store Admin", role="admin",
                         password_hash=hash_password(os.environ.get("SEED_ADMIN_PASSWORD", "Admin@12345")))
            shopper = User(email="demo@stylesense.dev", full_name="Demo Shopper", role="customer",
                           password_hash=hash_password(os.environ.get("SEED_CUSTOMER_PASSWORD", "Shopper@123")))
            shopper.preferences = UserPreference(styles=["Ethnic", "Bohemian"], colours=["Mustard", "Emerald"], occasions=["Festive", "Vacation"], budget_max=5000)
            fresh = User(email="new@stylesense.dev", full_name="New Shopper", role="customer",
                         password_hash=hash_password(os.environ.get("SEED_CUSTOMER_PASSWORD", "Shopper@123")))
            fresh.preferences = UserPreference(styles=[], colours=[], occasions=[])
            db.add_all([admin, shopper, fresh])
            db.flush()
            # A little browsing history for the demo shopper so personalised recommendations are visible immediately.
            ethnic = [p for p in products if p.style == "Ethnic"][:40]
            boho = [p for p in products if p.style == "Bohemian"][:40]
            for p in (ethnic[1], ethnic[7], boho[3]):
                db.add(WishlistItem(user_id=shopper.id, product_id=p.id))
            now = utcnow()
            for i, p in enumerate(ethnic[10:16] + boho[5:9]):
                db.add(Interaction(user_id=shopper.id, product_id=p.id, kind="view", source="browse", created_at=now - timedelta(hours=i + 1)))
            summary["demo_users"] = 3
        db.commit()
        return summary
    finally:
        db.close()


def main() -> None:
    print(f"Creating database '{settings.db_name}' on {settings.db_host}:{settings.db_port} ...")
    create_database()
    reset_tables()
    summary = load_sample_data()
    print("Loaded sample data:", summary)
    if "--no-train" not in sys.argv:
        print("Training models ...")
        from ml.train import run
        run()
    print("Done.")


if __name__ == "__main__":
    main()
