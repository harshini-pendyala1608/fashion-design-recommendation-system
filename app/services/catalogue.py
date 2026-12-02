"""Catalogue queries and product serialisation."""
from __future__ import annotations

from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session

from app.models import Product
from ml import artifacts

SORTS = {
    "newest": Product.id.desc(),
    "price_asc": Product.price.asc(),
    "price_desc": Product.price.desc(),
    "name": Product.name.asc(),
}
FILTER_FIELDS = ["category_group", "category", "colour", "style", "occasion", "season", "material"]


def product_dict(p: Product, cluster_names: dict[int, str] | None = None) -> dict:
    names = cluster_names if cluster_names is not None else artifacts.cluster_names()
    return {
        "id": p.id, "name": p.name, "brand": p.brand, "description": p.description,
        "category": p.category, "category_group": p.category_group, "colour": p.colour, "style": p.style,
        "occasion": p.occasion, "season": p.season, "material": p.material, "price": float(p.price),
        "image": p.image_url or f"/api/products/{p.id}/image.svg",
        "image_url": p.image_url,
        "cluster_id": p.cluster_id, "cluster_name": names.get(p.cluster_id) if p.cluster_id is not None else None,
        "is_active": p.is_active,
    }


def _apply_filters(stmt: Select, filters: dict) -> Select:
    for field in FILTER_FIELDS:
        values = filters.get(field)
        if values:
            stmt = stmt.where(getattr(Product, field).in_(values))
    if filters.get("min_price") is not None:
        stmt = stmt.where(Product.price >= filters["min_price"])
    if filters.get("max_price") is not None:
        stmt = stmt.where(Product.price <= filters["max_price"])
    if filters.get("q"):
        like = f"%{filters['q'].strip()}%"
        stmt = stmt.where(or_(Product.name.like(like), Product.brand.like(like), Product.description.like(like)))
    if filters.get("cluster_id") is not None:
        stmt = stmt.where(Product.cluster_id == filters["cluster_id"])
    return stmt


def search(db: Session, filters: dict, sort: str = "newest", page: int = 1, page_size: int = 24, include_inactive: bool = False) -> dict:
    base = select(Product)
    if not include_inactive:
        base = base.where(Product.is_active.is_(True))
    filtered = _apply_filters(base, filters)
    total = db.scalar(select(func.count()).select_from(filtered.subquery()))
    rows = db.scalars(filtered.order_by(SORTS.get(sort, SORTS["newest"]), Product.id.desc()).offset((page - 1) * page_size).limit(page_size)).all()

    # Facet counts reflect all other active filters, so users see how many items each option would return.
    facets = {}
    for field in ["category_group", "colour", "style", "occasion", "season"]:
        others = {k: v for k, v in filters.items() if k != field}
        stmt = _apply_filters(base, others).with_only_columns(getattr(Product, field), func.count()).group_by(getattr(Product, field))
        facets[field] = sorted(({"value": v, "count": c} for v, c in db.execute(stmt).all()), key=lambda f: -f["count"])

    names = artifacts.cluster_names()
    return {
        "items": [product_dict(p, names) for p in rows],
        "total": int(total or 0),
        "page": page,
        "page_size": page_size,
        "pages": max(1, -(-int(total or 0) // page_size)),
        "facets": facets,
    }
