"""Request and response models (validation happens here, before any business logic runs)."""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from data.generate_dataset import CATEGORY_GROUP, COLOURS, MATERIALS, OCCASIONS, SEASONS, STYLES

STYLE_NAMES = list(STYLES)
CATEGORIES = list(CATEGORY_GROUP)


def _one_of(value: str, allowed: list[str], field: str) -> str:
    if value not in allowed:
        raise ValueError(f"{field} must be one of: {', '.join(allowed)}")
    return value


class RegisterIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)

    @field_validator("password")
    @classmethod
    def strong(cls, v: str) -> str:
        if not any(c.isalpha() for c in v) or not any(c.isdigit() for c in v):
            raise ValueError("Password must contain at least one letter and one number")
        return v

    @field_validator("full_name")
    @classmethod
    def strip_name(cls, v: str) -> str:
        v = v.strip()
        if len(v) < 2:
            raise ValueError("Name is too short")
        return v


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class PreferencesIn(BaseModel):
    styles: list[str] = Field(default_factory=list, max_length=6)
    colours: list[str] = Field(default_factory=list, max_length=15)
    occasions: list[str] = Field(default_factory=list, max_length=7)
    budget_max: int | None = Field(default=None, ge=200, le=100000)

    @field_validator("styles")
    @classmethod
    def v_styles(cls, v):
        return [_one_of(s, STYLE_NAMES, "Style") for s in dict.fromkeys(v)]

    @field_validator("colours")
    @classmethod
    def v_colours(cls, v):
        return [_one_of(s, COLOURS, "Colour") for s in dict.fromkeys(v)]

    @field_validator("occasions")
    @classmethod
    def v_occasions(cls, v):
        return [_one_of(s, OCCASIONS, "Occasion") for s in dict.fromkeys(v)]


class ProductAttributes(BaseModel):
    category: str
    colour: str
    occasion: str
    season: str
    material: str
    price: float = Field(gt=0, le=1_000_000)

    @field_validator("category")
    @classmethod
    def v_cat(cls, v):
        return _one_of(v, CATEGORIES, "Category")

    @field_validator("colour")
    @classmethod
    def v_col(cls, v):
        return _one_of(v, COLOURS, "Colour")

    @field_validator("occasion")
    @classmethod
    def v_occ(cls, v):
        return _one_of(v, OCCASIONS, "Occasion")

    @field_validator("season")
    @classmethod
    def v_sea(cls, v):
        return _one_of(v, SEASONS, "Season")

    @field_validator("material")
    @classmethod
    def v_mat(cls, v):
        return _one_of(v, MATERIALS, "Material")


class ProductIn(ProductAttributes):
    name: str = Field(min_length=3, max_length=150)
    brand: str = Field(min_length=1, max_length=80)
    description: str | None = Field(default=None, max_length=2000)
    style: str | None = None  # left empty -> predicted by the style classifier
    image_url: str | None = Field(default=None, max_length=500)

    @field_validator("style")
    @classmethod
    def v_style(cls, v):
        return None if v in (None, "") else _one_of(v, STYLE_NAMES, "Style")

    @field_validator("image_url")
    @classmethod
    def v_url(cls, v):
        if v in (None, ""):
            return None
        if not v.startswith("https://"):
            raise ValueError("Image URL must start with https://")
        return v


class ProductOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    brand: str
    description: str | None
    category: str
    category_group: str
    colour: str
    style: str
    occasion: str
    season: str
    material: str
    price: float
    image_url: str | None
    cluster_id: int | None
    is_active: bool
