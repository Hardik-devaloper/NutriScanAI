from typing import Any, Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator


class OrderLineIn(BaseModel):
    menu_item_id: int = Field(gt=0)
    quantity: int = Field(ge=1, le=20)


class OrderCreateIn(BaseModel):
    restaurant_id: int = Field(gt=0)
    idempotency_key: str = Field(min_length=8, max_length=100)
    fulfillment: Literal["pickup", "delivery"] = "pickup"
    payment_method: Literal["demo"] = "demo"
    customer_name: str | None = Field(default=None, min_length=1, max_length=100)
    customer_phone: str = Field(default="", max_length=32)
    address: str | None = Field(default=None, max_length=500)
    instructions: str = Field(default="", max_length=500)
    items: list[OrderLineIn] = Field(min_length=1, max_length=30)

    @field_validator("idempotency_key")
    @classmethod
    def _clean_key(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 8:
            raise ValueError("idempotency_key must be at least 8 non-whitespace characters.")
        return cleaned


class StatusUpdateIn(BaseModel):
    status: Literal[
        "ACCEPTED",
        "PREPARING",
        "READY_FOR_PICKUP",
        "OUT_FOR_DELIVERY",
        "DELIVERED",
        "REJECTED",
    ]
    reason: str | None = Field(default=None, max_length=300)


class MenuSearchIn(BaseModel):
    ingredients: list[str] = Field(default_factory=list, max_length=25)
    meal_type: str | None = Field(default=None, max_length=24)
    nutrition_preference: str | None = Field(default=None, max_length=32)
    cuisine: str | None = Field(default=None, max_length=80)
    diet: str | None = Field(default=None, max_length=24)
    max_price: int | None = Field(default=None, ge=0, le=100000)
    allergies: list[str] = Field(default_factory=list, max_length=20)
    excluded_ingredients: list[str] = Field(default_factory=list, max_length=25)
    limit: int = Field(default=50, ge=1, le=200)
    offset: int = Field(default=0, ge=0)


class RecommendationIn(BaseModel):
    ingredients: list[str] = Field(min_length=1, max_length=25)
    meal_type: str = Field(default="lunch", max_length=24)
    nutrition_preference: str = Field(default="balanced", max_length=32)
    cuisine: str = Field(default="Any cuisine", max_length=80)
    diet: str = Field(default="Any diet", max_length=24)
    max_price: int = Field(default=500, ge=0, le=100000)
    allergies: list[str] = Field(default_factory=list, max_length=20)
    excluded_ingredients: list[str] = Field(default_factory=list, max_length=25)

    @field_validator("ingredients")
    @classmethod
    def _clean_ingredients(cls, items: list[str]) -> list[str]:
        cleaned = [x.strip() for x in items if x and x.strip()]
        if not cleaned:
            raise ValueError("At least one non-empty ingredient is required.")
        for item in cleaned:
            if len(item) > 60:
                raise ValueError("Each ingredient name must be 60 characters or fewer.")
        return cleaned


class MenuAvailabilityIn(BaseModel):
    is_available: bool


class MenuPriceIn(BaseModel):
    price_paise: int = Field(ge=1, le=10000000)


class MenuItemCreateIn(BaseModel):
    name: str = Field(min_length=2, max_length=140)
    description: str = Field(default="", max_length=600)
    price_paise: int = Field(ge=100, le=10000000)
    ingredients: list[str] = Field(default_factory=list, max_length=40)
    allergens: list[str] = Field(default_factory=list, max_length=20)
    nutrition: dict[str, Any] = Field(default_factory=dict)
    nutrition_status: Literal["estimated", "verified", "unknown"] = "estimated"
    diet: Literal["vegetarian", "vegan", "eggitarian", "non_vegetarian"] = "vegetarian"
    meal_types: list[Literal["breakfast", "lunch", "dinner", "snack"]] = Field(
        default_factory=lambda: ["lunch", "dinner"],
        min_length=1,
    )
    prep_minutes: int = Field(default=20, ge=1, le=180)
    is_available: bool = True

    @field_validator("name")
    @classmethod
    def _clean_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Dish name must be at least 2 characters.")
        return cleaned


class MenuItemUpdateIn(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=140)
    description: str | None = Field(default=None, max_length=600)
    price_paise: int | None = Field(default=None, ge=100, le=10000000)
    ingredients: list[str] | None = Field(default=None, max_length=40)
    allergens: list[str] | None = Field(default=None, max_length=20)
    nutrition: dict[str, Any] | None = None
    nutrition_status: Literal["estimated", "verified", "unknown"] | None = None
    diet: Literal["vegetarian", "vegan", "eggitarian", "non_vegetarian"] | None = None
    meal_types: list[Literal["breakfast", "lunch", "dinner", "snack"]] | None = Field(
        default=None,
        min_length=1,
    )
    prep_minutes: int | None = Field(default=None, ge=1, le=180)
    is_available: bool | None = None


class RefundIn(BaseModel):
    reason: str = Field(min_length=3, max_length=300)


class OrderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    status: str
    fulfillment: str
    subtotal_paise: int
    delivery_paise: int
    total_paise: int
    payment_status: str
    commission_paise: int
