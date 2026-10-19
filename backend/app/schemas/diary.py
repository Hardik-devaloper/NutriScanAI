import datetime as dt
from enum import Enum
from typing import Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator


class MealType(str, Enum):
    BREAKFAST = "breakfast"
    LUNCH = "lunch"
    DINNER = "dinner"
    SNACK = "snack"


class MealEntryCreate(BaseModel):
    food_id: int = Field(..., description="ID of verified catalog food")
    meal_type: MealType = Field(..., description="Meal section: breakfast, lunch, dinner, snack")
    portion_unit: str = Field(..., min_length=1, max_length=50, description="Portion unit name (e.g. katori, cup, g, piece)")
    portion_quantity: float = Field(..., gt=0, description="Quantity consumed; must be strictly positive (> 0)")
    date: Optional[dt.date] = Field(None, description="Date of meal entry (defaults to today UTC)")
    preparation_state: str = Field(default="raw", description="Preparation state (raw or cooked)")

    @field_validator("portion_quantity")
    @classmethod
    def validate_positive_quantity(cls, v: float) -> float:
        if v <= 0:
            raise ValueError("portion_quantity must be strictly positive (> 0).")
        return v


class MealEntryUpdate(BaseModel):
    portion_quantity: Optional[float] = Field(None, gt=0, description="Updated quantity consumed (> 0)")
    portion_unit: Optional[str] = Field(None, min_length=1, max_length=50, description="Updated portion unit")
    meal_type: Optional[MealType] = Field(None, description="Updated meal type")
    date: Optional[dt.date] = Field(None, description="Updated entry date")
    preparation_state: Optional[str] = Field(None, description="Updated preparation state")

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
    logged_at: dt.datetime
    created_at: dt.datetime
    updated_at: dt.datetime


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
