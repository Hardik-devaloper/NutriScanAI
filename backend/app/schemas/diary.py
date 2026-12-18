import datetime as dt
from enum import Enum
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


EntrySourceLiteral = Literal["catalog", "custom", "scanned", "recipe"]


def _normalize_meal_type_input(value: Any) -> Any:
    if isinstance(value, str):
        cleaned = value.strip().lower()
        if cleaned == "snacks":
            return "snack"
        return cleaned
    return value


class MealType(str, Enum):
    BREAKFAST = "breakfast"
    LUNCH = "lunch"
    DINNER = "dinner"
    SNACK = "snack"


class MealEntryCreate(BaseModel):
    client_id: Optional[str] = Field(None, min_length=1, max_length=64)
    entry_source: EntrySourceLiteral = Field(
        default="catalog",
        description="Origin of food item: catalog, custom, scanned, or recipe",
    )
    food_id: Optional[int] = Field(None, description="ID of verified catalog food")
    recipe_id: Optional[int] = Field(None, description="ID of user-owned saved recipe")
    meal_type: MealType = Field(..., description="Meal section: breakfast, lunch, dinner, snack (or snacks)")
    portion_unit: str = Field(
        default="serving",
        min_length=1,
        max_length=50,
        description="Portion unit name (e.g. katori, cup, g, piece, serving)",
    )
    portion_quantity: float = Field(
        default=1.0,
        gt=0,
        description="Quantity consumed; must be strictly positive (> 0)",
    )
    date: Optional[dt.date] = Field(None, description="Date of meal entry (defaults to today UTC)")
    preparation_state: str = Field(default="raw", description="Preparation state (raw or cooked)")
    food_name: Optional[str] = Field(None, min_length=1, max_length=200)
    gram_weight_consumed: Optional[float] = Field(None, gt=0)
    calories: Optional[float] = Field(None, ge=0)
    protein: Optional[float] = Field(None, ge=0)
    carbs: Optional[float] = Field(None, ge=0)
    fat: Optional[float] = Field(None, ge=0)
    fiber: Optional[float] = Field(None, ge=0)
    sugar: Optional[float] = Field(None, ge=0)
    sodium_mg: Optional[float] = Field(None, ge=0)
    data_confidence: Optional[str] = Field(None, max_length=50)
    extra_macros: Optional[Dict[str, float]] = None
    logged_at: Optional[dt.datetime] = None

    @field_validator("meal_type", mode="before")
    @classmethod
    def normalize_meal_type(cls, v: Any) -> Any:
        return _normalize_meal_type_input(v)

    @field_validator("portion_quantity")
    @classmethod
    def validate_positive_quantity(cls, v: float) -> float:
        if v <= 0:
            raise ValueError("portion_quantity must be strictly positive (> 0).")
        return v

    @model_validator(mode="after")
    def validate_source_fields(self) -> "MealEntryCreate":
        if self.food_id is not None:
            return self
        if self.recipe_id is not None:
            if self.entry_source == "catalog":
                self.entry_source = "recipe"
            return self
        if self.food_name and self.calories is not None:
            if self.entry_source == "catalog":
                self.entry_source = "custom"
            return self
        raise ValueError(
            "Provide either food_id (catalog), recipe_id (recipe), or food_name + calories (custom/scanned)."
        )


class MealEntrySyncItem(MealEntryCreate):
    client_id: str = Field(..., min_length=1, max_length=64)
    updated_at: Optional[dt.datetime] = None
    deleted_at: Optional[dt.datetime] = None


class MealEntrySyncRequest(BaseModel):
    items: List[MealEntrySyncItem] = Field(default_factory=list, max_length=500)


class MealEntryUpdate(BaseModel):
    portion_quantity: Optional[float] = Field(None, gt=0, description="Updated quantity consumed (> 0)")
    portion_unit: Optional[str] = Field(None, min_length=1, max_length=50, description="Updated portion unit")
    meal_type: Optional[MealType] = Field(None, description="Updated meal type")
    date: Optional[dt.date] = Field(None, description="Updated entry date")
    preparation_state: Optional[str] = Field(None, description="Updated preparation state")
    food_name: Optional[str] = Field(None, min_length=1, max_length=200)
    gram_weight_consumed: Optional[float] = Field(None, gt=0)
    calories: Optional[float] = Field(None, ge=0)
    protein: Optional[float] = Field(None, ge=0)
    carbs: Optional[float] = Field(None, ge=0)
    fat: Optional[float] = Field(None, ge=0)
    fiber: Optional[float] = Field(None, ge=0)
    sugar: Optional[float] = Field(None, ge=0)
    sodium_mg: Optional[float] = Field(None, ge=0)
    extra_macros: Optional[Dict[str, float]] = None

    @field_validator("meal_type", mode="before")
    @classmethod
    def normalize_meal_type_optional(cls, v: Any) -> Any:
        return _normalize_meal_type_input(v)

    @field_validator("portion_quantity")
    @classmethod
    def validate_positive_quantity_optional(cls, v: Optional[float]) -> Optional[float]:
        if v is not None and v <= 0:
            raise ValueError("portion_quantity must be strictly positive (> 0).")
        return v


class MealEntryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    client_id: Optional[str] = None
    entry_source: str = "catalog"
    recipe_id: Optional[int] = None
    date: dt.date
    meal_type: str
    food_id: Optional[int] = None
    portion_id: Optional[int] = None
    food_name: str
    portion_unit: str
    portion_quantity: float
    gram_weight_consumed: float
    calories: float
    protein: float
    carbs: float
    fat: float
    fiber: Optional[float] = None
    sugar: Optional[float] = None
    sodium_mg: Optional[float] = None
    data_confidence: str
    extra_macros: Optional[Dict[str, float]] = None
    logged_at: dt.datetime
    created_at: dt.datetime
    updated_at: dt.datetime
    deleted_at: Optional[dt.datetime] = None


class DailyNutrientSummary(BaseModel):
    consumed: float
    target: Optional[float] = None
    unit: str = "g"


class DailyCalorieSummary(BaseModel):
    consumed: float
    target: Optional[int] = None
    remaining: Optional[float] = None
    unit: str = "kcal"


class MicronutrientSummaryItem(BaseModel):
    known_subtotal: float
    is_complete: bool
    missing_count: int
    unit: str = "g"


class MealSectionSummary(BaseModel):
    meal_type: str
    total_calories: float
    total_protein: float
    total_carbs: float
    total_fat: float
    items: List[MealEntryResponse] = Field(default_factory=list)


class DailyDiarySummaryResponse(BaseModel):
    date: dt.date
    target_calories: Optional[int] = None
    calories: DailyCalorieSummary
    macros: Dict[str, DailyNutrientSummary]
    micronutrients: Dict[str, MicronutrientSummaryItem]
    meals: Dict[str, MealSectionSummary]
    total_entries: int
