"""Shared API/MCP schemas. Prices in outputs are integer paise."""

from typing import Literal, Any
from pydantic import BaseModel, Field, ConfigDict, field_validator, model_validator

Diet = Literal["veg", "jain", "eggetarian", "nonveg"]
ALIASES = {
    "peanut": "peanuts",
    "groundnut": "peanuts",
    "groundnuts": "peanuts",
    "dairy": "milk",
    "eggs": "egg",
    "soya": "soy",
    "cashew": "tree_nuts",
    "cashews": "tree_nuts",
    "almonds": "tree_nuts",
    "tree nuts": "tree_nuts",
    "tree_nut": "tree_nuts",
}


def allergens(values):
    return sorted(
        set(
            ALIASES.get(str(v).strip().lower(), str(v).strip().lower())
            for v in values
            if str(v).strip()
        )
    )


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Profile(Strict):
    name: str = Field(default="Food lover", max_length=80)
    diet: Diet = "veg"
    allergens: list[str] = Field(default_factory=list, max_length=30)
    city: str = Field(default="Bengaluru", min_length=1, max_length=80)
    budget: float = Field(default=500, gt=0, le=100000)
    address: str = Field(default="", max_length=500)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)

    @model_validator(mode="after")
    def coordinates_pair(self):
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError("Provide both latitude and longitude, or leave both empty.")
        return self

    @field_validator("allergens")
    @classmethod
    def normalize(cls, v):
        return allergens(v)


class Signup(Profile):
    email: str = Field(
        min_length=5, max_length=200, pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$"
    )
    password: str = Field(min_length=10, max_length=128)


class Login(Strict):
    email: str = Field(max_length=200)
    password: str = Field(max_length=128)


class Search(Strict):
    query: str = Field(default="", max_length=120)
    cuisine: str = Field(default="", max_length=60)
    city: str | None = None
    diet: Diet | None = None
    allergens: list[str] = Field(default_factory=list)
    max_price: float | None = Field(default=None, gt=0)
    max_eta: int | None = Field(default=None, ge=1, le=240)
    min_rating: float = Field(default=0, ge=0, le=5)
    min_spice: int = Field(default=0, ge=0, le=5)
    max_spice: int = Field(default=5, ge=0, le=5)
    sort: Literal["recommended", "price", "eta", "rating"] = "recommended"
    limit: int = Field(default=24, ge=1, le=100)
    offset: int = Field(default=0, ge=0)


class CartEdit(Strict):
    dish_id: str
    quantity: int = Field(default=1, ge=0, le=20, strict=True)
    replace_dish_id: str | None = None
    expected_version: int | None = None
    group_id: str | None = None


class ToolResult(BaseModel):
    ok: bool = True
    data: dict[str, Any] = Field(default_factory=dict)
    code: str | None = None
    message: str | None = None


class Chat(Strict):
    message: str = Field(min_length=1, max_length=2000)
    language: Literal["en", "hi"] = "en"


class CatalogueRestaurant(Strict):
    @model_validator(mode="before")
    @classmethod
    def supplied_fields(cls, value):
        value = dict(value)
        for old, new in (("lat", "latitude"), ("lng", "longitude"), ("is_open", "open")):
            if old in value:
                value[new] = value.pop(old)
        return value

    id: str
    name: str
    city: str
    cuisine: str
    rating: float = Field(ge=0, le=5)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    open: bool = True
    description: str = ""
    delivery_fee_paise: int = Field(default=2000, ge=0)
    open_hours: str = ""
    price_band: int = Field(default=1, ge=1, le=4)


class CatalogueDish(Strict):
    @model_validator(mode="before")
    @classmethod
    def supplied_fields(cls, value):
        from decimal import Decimal
        value = dict(value)
        if "veg_type" in value:
            kind = value["veg_type"]
            value["diet"] = "jain" if kind == "veg" and value.get("jain_friendly") else {"veg": "veg", "egg": "eggetarian", "nonveg": "nonveg"}[kind]
        if "price" in value:
            value["price_paise"] = int(Decimal(str(value.pop("price"))) * 100)
        if "spice_level" in value:
            value["spice"] = value.pop("spice_level")
        return value

    id: str
    restaurant_id: str
    name: str
    diet: Diet
    veg_type: Literal["veg", "egg", "nonveg"] | None = None
    jain_friendly: bool = False
    rating: float = Field(default=0, ge=0, le=5)
    allergens: list[str] | None
    spice: int = Field(ge=0, le=5)
    price_paise: int = Field(gt=0)
    prep_minutes: int = Field(gt=0, le=180)
    category: str = "Meals"
    available: bool = True

    @field_validator("allergens")
    @classmethod
    def normalize(cls, v):
        return None if v is None else allergens(v)
