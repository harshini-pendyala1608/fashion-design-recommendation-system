from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Interaction, Product, User, UserPreference, WishlistItem
from app.schemas import PreferencesIn
from app.security import current_user
from app.services.catalogue import product_dict
from ml import artifacts

router = APIRouter(prefix="/api/me", tags=["me"])
SOURCES = {"browse", "search", "for_you", "similar", "complete_look", "collection", "wishlist", "history"}


class ViewIn(BaseModel):
    source: str = Field("browse", max_length=30)


@router.get("/preferences")
def get_preferences(user: User = Depends(current_user), db: Session = Depends(get_db)):
    p = db.get(UserPreference, user.id) or UserPreference(styles=[], colours=[], occasions=[])
    return {"styles": p.styles or [], "colours": p.colours or [], "occasions": p.occasions or [], "budget_max": p.budget_max}


@router.put("/preferences")
def save_preferences(body: PreferencesIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    p = db.get(UserPreference, user.id)
    if p is None:
        p = UserPreference(user_id=user.id)
        db.add(p)
    p.styles, p.colours, p.occasions, p.budget_max = body.styles, body.colours, body.occasions, body.budget_max
    db.commit()
    return get_preferences(user, db)


@router.get("/wishlist")
def wishlist(user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.execute(
        select(Product, WishlistItem.created_at).join(WishlistItem, WishlistItem.product_id == Product.id)
        .where(WishlistItem.user_id == user.id, Product.is_active.is_(True)).order_by(WishlistItem.created_at.desc())
    ).all()
    names = artifacts.cluster_names()
    return [{**product_dict(p, names), "saved_at": ts.isoformat() + "Z"} for p, ts in rows]


@router.post("/wishlist/{product_id}", status_code=201)
def add_to_wishlist(product_id: int, body: ViewIn | None = None, user: User = Depends(current_user), db: Session = Depends(get_db)):
    p = db.get(Product, product_id)
    if p is None or not p.is_active:
        raise HTTPException(404, "Product not found.")
    db.add(WishlistItem(user_id=user.id, product_id=product_id))
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        return {"ok": True, "already_saved": True}
    source = body.source if body and body.source in SOURCES else "browse"
    db.add(Interaction(user_id=user.id, product_id=product_id, kind="wishlist_add", source=source))
    db.commit()
    return {"ok": True}


@router.delete("/wishlist/{product_id}")
def remove_from_wishlist(product_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    res = db.execute(delete(WishlistItem).where(WishlistItem.user_id == user.id, WishlistItem.product_id == product_id))
    if res.rowcount:
        db.add(Interaction(user_id=user.id, product_id=product_id, kind="wishlist_remove", source="wishlist"))
    db.commit()
    return {"ok": True, "removed": bool(res.rowcount)}


@router.post("/views/{product_id}", status_code=201)
def record_view(product_id: int, body: ViewIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    p = db.get(Product, product_id)
    if p is None or not p.is_active:
        raise HTTPException(404, "Product not found.")
    db.add(Interaction(user_id=user.id, product_id=product_id, kind="view", source=body.source if body.source in SOURCES else "browse"))
    db.commit()
    return {"ok": True}


@router.get("/history")
def history(user: User = Depends(current_user), db: Session = Depends(get_db), limit: int = Query(30, ge=1, le=100)):
    """Most recent view of each product, newest first."""
    rows = db.execute(
        select(Interaction.product_id, Interaction.created_at).where(Interaction.user_id == user.id, Interaction.kind == "view")
        .order_by(Interaction.created_at.desc(), Interaction.id.desc()).limit(500)
    ).all()
    seen, ordered = set(), []
    for pid, ts in rows:
        if pid not in seen:
            seen.add(pid)
            ordered.append((pid, ts))
        if len(ordered) == limit:
            break
    products = {p.id: p for p in db.scalars(select(Product).where(Product.id.in_([pid for pid, _ in ordered]), Product.is_active.is_(True)))}
    names = artifacts.cluster_names()
    return [{**product_dict(products[pid], names), "viewed_at": ts.isoformat() + "Z"} for pid, ts in ordered if pid in products]


@router.delete("/history")
def clear_history(user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.execute(delete(Interaction).where(Interaction.user_id == user.id, Interaction.kind == "view"))
    db.commit()
    return {"ok": True}
