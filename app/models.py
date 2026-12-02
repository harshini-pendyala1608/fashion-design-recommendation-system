"""SQLAlchemy models. db/schema.sql is generated from these (python -m scripts.export_schema)."""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    JSON, Boolean, CheckConstraint, DateTime, Enum, ForeignKey, Index, Integer, Numeric, String, Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(150), unique=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(100), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(Enum("customer", "admin", name="user_role"), nullable=False, default="customer")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)

    preferences: Mapped["UserPreference | None"] = relationship(back_populates="user", uselist=False, cascade="all, delete-orphan")


class UserPreference(Base):
    __tablename__ = "user_preferences"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    styles: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    colours: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    occasions: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    budget_max: Mapped[int | None] = mapped_column(Integer, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    user: Mapped[User] = relationship(back_populates="preferences")


class Product(Base):
    __tablename__ = "products"
    __table_args__ = (
        CheckConstraint("price > 0", name="chk_products_price"),
        Index("idx_products_filters", "category_group", "style", "occasion"),
    )
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    brand: Mapped[str] = mapped_column(String(80), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    category: Mapped[str] = mapped_column(String(40), nullable=False)
    category_group: Mapped[str] = mapped_column(String(40), nullable=False)
    colour: Mapped[str] = mapped_column(String(30), nullable=False)
    style: Mapped[str] = mapped_column(String(30), nullable=False)
    occasion: Mapped[str] = mapped_column(String(30), nullable=False)
    season: Mapped[str] = mapped_column(String(30), nullable=False)
    material: Mapped[str] = mapped_column(String(30), nullable=False)
    price: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False)
    image_url: Mapped[str | None] = mapped_column(String(500), nullable=True)  # optional real photo; SVG illustration used otherwise
    cluster_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)  # written by the ML pipeline
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow, onupdate=utcnow)


class WishlistItem(Base):
    __tablename__ = "wishlist_items"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)


class Interaction(Base):
    """Every view, wishlist change and recommendation click. Drives history, personalisation and analytics."""
    __tablename__ = "interactions"
    __table_args__ = (Index("idx_interactions_user_time", "user_id", "created_at"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), nullable=False)
    kind: Mapped[str] = mapped_column(Enum("view", "wishlist_add", "wishlist_remove", name="interaction_kind"), nullable=False)
    source: Mapped[str] = mapped_column(String(30), nullable=False, default="browse")  # browse | for_you | similar | complete_look
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)


class Basket(Base):
    """A set of products chosen together. Input for Apriori association rule mining."""
    __tablename__ = "baskets"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source: Mapped[str] = mapped_column(Enum("synthetic", "wishlist", name="basket_source"), nullable=False, default="synthetic")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)


class BasketItem(Base):
    __tablename__ = "basket_items"
    basket_id: Mapped[int] = mapped_column(ForeignKey("baskets.id", ondelete="CASCADE"), primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), primary_key=True)
