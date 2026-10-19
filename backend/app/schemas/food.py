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
    portions: List[FoodPortionResponse] = Field(default_factory=list)


class FoodDetailResponse(FoodSearchItem):
    pass
