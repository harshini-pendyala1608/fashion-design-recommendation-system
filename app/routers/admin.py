from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Interaction, Product, User, WishlistItem
from app.schemas import ProductAttributes, ProductIn
from app.security import require_admin
from app.services import catalogue
from data.generate_dataset import CATEGORY_GROUP
from ml import artifacts
from ml.classification import predict_style

router = APIRouter(prefix="/api/admin", tags=["admin"], dependencies=[Depends(require_admin)])


@router.get("/products")
def admin_products(
    db: Session = Depends(get_db), q: str | None = Query(None, max_length=100), status: str = Query("all", pattern="^(all|active|inactive)$"),
    page: int = Query(1, ge=1), page_size: int = Query(25, ge=1, le=100),
):
    result = catalogue.search(db, {"q": q}, "newest", page, page_size, include_inactive=True) if status == "all" else None
    if status != "all":
        stmt = select(Product).where(Product.is_active.is_(status == "active"))
        if q:
            stmt = stmt.where(Product.name.like(f"%{q}%"))
        total = db.scalar(select(func.count()).select_from(stmt.subquery()))
        rows = db.scalars(stmt.order_by(Product.id.desc()).offset((page - 1) * page_size).limit(page_size)).all()
        result = {"items": [catalogue.product_dict(p) for p in rows], "total": total, "page": page, "page_size": page_size, "pages": max(1, -(-total // page_size))}
    result.pop("facets", None)
    return result


def _style_for(body: ProductIn) -> tuple[str, dict | None]:
    if body.style:
        return body.style, None
    try:
        prediction = predict_style(artifacts.get()["style_model"], body.model_dump())
    except artifacts.ModelsNotTrained:
        raise HTTPException(400, "Choose a style (the style model has not been trained yet).")
    return prediction["style"], prediction


@router.post("/products", status_code=201)
def create_product(body: ProductIn, db: Session = Depends(get_db)):
    style, prediction = _style_for(body)
    data = body.model_dump(exclude={"style"})
    p = Product(**data, style=style, category_group=CATEGORY_GROUP[body.category], is_active=True)
    db.add(p)
    db.commit()
    return {**catalogue.product_dict(p), "predicted_style": prediction}


@router.put("/products/{product_id}")
def update_product(product_id: int, body: ProductIn, db: Session = Depends(get_db)):
    p = db.get(Product, product_id)
    if p is None:
        raise HTTPException(404, "Product not found.")
    style, prediction = _style_for(body)
    for key, value in body.model_dump(exclude={"style"}).items():
        setattr(p, key, value)
    p.style, p.category_group = style, CATEGORY_GROUP[body.category]
    db.commit()
    return {**catalogue.product_dict(p), "predicted_style": prediction}


@router.delete("/products/{product_id}")
def deactivate_product(product_id: int, db: Session = Depends(get_db)):
    """Soft delete: keeps history and training data consistent; the product disappears from the shop."""
    p = db.get(Product, product_id)
    if p is None:
        raise HTTPException(404, "Product not found.")
    p.is_active = False
    db.commit()
    return {"ok": True}


@router.post("/products/{product_id}/restore")
def restore_product(product_id: int, db: Session = Depends(get_db)):
    p = db.get(Product, product_id)
    if p is None:
        raise HTTPException(404, "Product not found.")
    p.is_active = True
    db.commit()
    return {"ok": True}


@router.post("/ml/predict-style")
def predict(body: ProductAttributes):
    try:
        return predict_style(artifacts.get()["style_model"], body.model_dump())
    except artifacts.ModelsNotTrained as exc:
        raise HTTPException(409, str(exc))


@router.get("/ml/metrics")
def ml_metrics():
    try:
        return artifacts.metrics()
    except artifacts.ModelsNotTrained as exc:
        raise HTTPException(404, str(exc))


@router.post("/ml/retrain")
def retrain():
    from ml.train import run
    try:
        return run(verbose=False)
    except RuntimeError as exc:
        raise HTTPException(400, str(exc))


@router.get("/analytics")
def analytics(db: Session = Depends(get_db)):
    """Engagement measured from real interactions in this database (none are fabricated)."""
    customers = db.scalar(select(func.count()).select_from(User).where(User.role == "customer"))
    products = db.scalar(select(func.count()).select_from(Product).where(Product.is_active.is_(True)))
    by_kind = dict(db.execute(select(Interaction.kind, func.count()).group_by(Interaction.kind)).all())
    views_by_source = dict(db.execute(select(Interaction.source, func.count()).where(Interaction.kind == "view").group_by(Interaction.source)).all())
    saves_by_source = dict(db.execute(select(Interaction.source, func.count()).where(Interaction.kind == "wishlist_add").group_by(Interaction.source)).all())
    rec_sources = {"for_you", "similar", "complete_look", "collection"}
    total_views = sum(views_by_source.values())
    rec_views = sum(v for k, v in views_by_source.items() if k in rec_sources)
    total_saves = sum(saves_by_source.values())
    rec_saves = sum(v for k, v in saves_by_source.items() if k in rec_sources)

    top_wishlisted = db.execute(
        select(Product.id, Product.name, func.count().label("n")).join(WishlistItem, WishlistItem.product_id == Product.id)
        .group_by(Product.id, Product.name).order_by(func.count().desc()).limit(8)
    ).all()
    top_viewed = db.execute(
        select(Product.id, Product.name, func.count().label("n")).join(Interaction, Interaction.product_id == Product.id)
        .where(Interaction.kind == "view").group_by(Product.id, Product.name).order_by(func.count().desc()).limit(8)
    ).all()
    return {
        "customers": customers,
        "active_products": products,
        "interactions": {"views": by_kind.get("view", 0), "wishlist_adds": by_kind.get("wishlist_add", 0), "wishlist_removes": by_kind.get("wishlist_remove", 0)},
        "views_by_source": views_by_source,
        "saves_by_source": saves_by_source,
        "recommendation_share_of_views": round(rec_views / total_views, 3) if total_views else None,
        "recommendation_share_of_saves": round(rec_saves / total_saves, 3) if total_saves else None,
        "top_wishlisted": [{"id": i, "name": n, "count": c} for i, n, c in top_wishlisted],
        "top_viewed": [{"id": i, "name": n, "count": c} for i, n, c in top_viewed],
    }
