from typing import List, Optional

from pydantic import BaseModel, Field


class ScannerAnalyzeRequest(BaseModel):
    image_base64: str = Field(..., min_length=32, description="Base64 encoded image bytes")
    mime_type: str = Field("image/jpeg", pattern=r"^image/(jpeg|jpg|png|webp)$")
    meal_type_hint: Optional[str] = Field(None, max_length=30)


class ScannedFoodItem(BaseModel):
    food_name: str
    estimated_serving_label: str
    estimated_grams: Optional[float] = None
    calories: Optional[float] = None
    protein_g: Optional[float] = None
    carbs_g: Optional[float] = None
    fat_g: Optional[float] = None
    fiber_g: Optional[float] = None
    in_catalog: bool = False
    food_id: Optional[int] = None
    data_confidence: str = "estimated"
    notes: Optional[str] = None


class ScannerAnalyzeResponse(BaseModel):
    dish_summary: str
    items: List[ScannedFoodItem] = Field(default_factory=list)
    disclaimer: str
    provider: str
    model: str
