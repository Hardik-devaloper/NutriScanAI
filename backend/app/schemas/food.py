from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field


class FoodPortionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    food_id: int
    unit_name: str
    gram_weight: float
    description: Optional[str] = None
    is_default: bool = False


class FoodSearchItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    regional_name: Optional[str] = None
    category: str
    dietary_type: str
    brand: Optional[str] = None
    barcode: Optional[str] = None
    data_source: str
    source_attribution: Optional[str] = None
    preparation_type: str
    data_confidence: str
    serving_basis: str = "100g"
    calories_per_100g: float
    protein_per_100g: float
    carbs_per_100g: float
    fat_per_100g: float
    fiber_per_100g: Optional[float] = None
    sugar_per_100g: Optional[float] = None
    sodium_mg_per_100g: Optional[float] = None
    created_by_user_id: Optional[int] = None
    portions: List[FoodPortionResponse] = Field(default_factory=list)


class FoodDetailResponse(FoodSearchItem):
    pass


class CustomFoodCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=200)
    regional_name: Optional[str] = Field(None, max_length=200)
    category: str = Field("Custom Food", min_length=2, max_length=100)
    dietary_type: str = Field("vegetarian", min_length=2, max_length=50)
    calories_per_100g: float = Field(..., ge=0, le=2000)
    protein_per_100g: float = Field(..., ge=0, le=100)
    carbs_per_100g: float = Field(..., ge=0, le=100)
    fat_per_100g: float = Field(..., ge=0, le=100)
    fiber_per_100g: Optional[float] = Field(None, ge=0, le=100)
    sugar_per_100g: Optional[float] = Field(None, ge=0, le=100)
    sodium_mg_per_100g: Optional[float] = Field(None, ge=0, le=20000)
    serving_unit_name: str = Field("serving", min_length=1, max_length=50)
    serving_gram_weight: float = Field(100.0, gt=0, le=5000)
    serving_description: Optional[str] = Field(None, max_length=150)
