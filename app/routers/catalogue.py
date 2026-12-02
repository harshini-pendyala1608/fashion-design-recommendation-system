from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.images import product_svg
from app.models import Product, User
from app.schemas import CATEGORIES, STYLE_NAMES
from app.security import current_user_optional
from app.services import catalogue, recommender
from data.generate_dataset import CATEGORY_GROUP, COLOURS, MATERIALS, OCCASIONS, SEASONS
from ml import artifacts

router = APIRouter(prefix="/api", tags=["catalogue"])


def _scored(items):
    names = artifacts.cluster_names()
    return [{**catalogue.product_dict(s.product, names), "score": s.score, "reasons": s.reasons} for s in items]


@router.get("/meta")
def meta():
    clusters = []
    try:
        clusters = [{"id": c["id"], "name": c["name"], "size": c["size"]} for c in artifacts.get()["cluster_profiles"]]
    except artifacts.ModelsNotTrained:
        pass
    return {
        "category_groups": sorted(set(CATEGORY_GROUP.values())),
        "categories": CATEGORIES,
        "category_to_group": CATEGORY_GROUP,
        "colours": COLOURS, "styles": STYLE_NAMES, "occasions": OCCASIONS, "seasons": SEASONS, "materials": MATERIALS,
        "clusters": clusters,
    }


@router.get("/products")
def list_products(
    db: Session = Depends(get_db),
    q: str | None = Query(None, max_length=100),
    category_group: list[str] = Query([]), category: list[str] = Query([]), colour: list[str] = Query([]),
    style: list[str] = Query([]), occasion: list[str] = Query([]), season: list[str] = Query([]), material: list[str] = Query([]),
    min_price: float | None = Query(None, ge=0), max_price: float | None = Query(None, ge=0),
    cluster_id: int | None = None,
    sort: str = Query("newest", pattern="^(newest|price_asc|price_desc|name)$"),
    page: int = Query(1, ge=1), page_size: int = Query(24, ge=1, le=100),
):
    filters = dict(q=q, category_group=category_group, category=category, colour=colour, style=style, occasion=occasion,
                   season=season, material=material, min_price=min_price, max_price=max_price, cluster_id=cluster_id)
    return catalogue.search(db, filters, sort, page, page_size)


def _get_active(db: Session, product_id: int) -> Product:
    p = db.get(Product, product_id)
    if p is None or not p.is_active:
        raise HTTPException(404, "Product not found.")
    return p


@router.get("/products/{product_id}")
def get_product(product_id: int, db: Session = Depends(get_db)):
    return catalogue.product_dict(_get_active(db, product_id))


@router.get("/products/{product_id}/image.svg")
def product_image(product_id: int, db: Session = Depends(get_db)):
    p = db.get(Product, product_id)
    if p is None:
        raise HTTPException(404, "Product not found.")
    return Response(product_svg(p.category, p.colour, p.name), media_type="image/svg+xml",
                    headers={"Cache-Control": "public, max-age=86400"})


@router.get("/products/{product_id}/similar")
def similar(product_id: int, db: Session = Depends(get_db), limit: int = Query(8, ge=1, le=24)):
    return _scored(recommender.similar_products(db, _get_active(db, product_id), limit))


@router.get("/products/{product_id}/complete-the-look")
def complete_look(product_id: int, db: Session = Depends(get_db), limit: int = Query(4, ge=1, le=8)):
    return _scored(recommender.complete_the_look(db, _get_active(db, product_id), limit))


@router.get("/recommendations")
def recommendations(db: Session = Depends(get_db), user: User | None = Depends(current_user_optional), limit: int = Query(12, ge=1, le=48)):
    result = recommender.recommend_for_user(db, user, limit)
    return {"strategy": result["strategy"], "items": _scored(result["items"])}


@router.get("/collections")
def collections(db: Session = Depends(get_db), per_collection: int = Query(4, ge=1, le=12)):
    """One 'style edit' per K-Means cluster, with a few representative products."""
    try:
        profiles = artifacts.get()["cluster_profiles"]
    except artifacts.ModelsNotTrained:
        return []
    names = artifacts.cluster_names()
    out = []
    for c in sorted(profiles, key=lambda c: -c["size"]):
        products = db.scalars(select(Product).where(Product.cluster_id == c["id"], Product.is_active.is_(True)).order_by(func.rand(c["id"])).limit(per_collection)).all()
        out.append({**c, "products": [catalogue.product_dict(p, names) for p in products]})
    return out
