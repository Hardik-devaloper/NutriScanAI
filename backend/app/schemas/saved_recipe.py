from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class SavedRecipeCreate(BaseModel):
    client_id: Optional[str] = Field(None, min_length=1, max_length=64)
    title: str = Field(..., min_length=1, max_length=200)
    description: Optional[str] = None
    servings: int = Field(2, ge=1, le=20)
    prep_time_minutes: Optional[int] = Field(None, ge=0, le=600)
    cook_time_minutes: Optional[int] = Field(None, ge=0, le=600)
    cuisine: Optional[str] = Field(None, max_length=80)
    ingredients: List[Dict[str, Any]] = Field(default_factory=list)
    instructions: List[str] = Field(default_factory=list)
    nutrition: Dict[str, Any] = Field(default_factory=dict)
    safety: Dict[str, Any] = Field(default_factory=dict)
    nutrition_explanation: Optional[str] = None
    estimated_cost_inr: Optional[str] = Field(None, max_length=100)


class SavedRecipeSyncItem(SavedRecipeCreate):
    client_id: str = Field(..., min_length=1, max_length=64)
    updated_at: Optional[datetime] = None
    deleted_at: Optional[datetime] = None


class SavedRecipeSyncRequest(BaseModel):
    items: List[SavedRecipeSyncItem] = Field(default_factory=list, max_length=200)


class SavedRecipeItem(BaseModel):
    id: int
    user_id: int
    client_id: str
    title: str
    description: Optional[str] = None
    servings: int
    prep_time_minutes: Optional[int] = None
    cook_time_minutes: Optional[int] = None
    cuisine: Optional[str] = None
    ingredients: List[Dict[str, Any]] = Field(default_factory=list)
    instructions: List[str] = Field(default_factory=list)
    nutrition: Dict[str, Any] = Field(default_factory=dict)
    safety: Dict[str, Any] = Field(default_factory=dict)
    nutrition_explanation: Optional[str] = None
    estimated_cost_inr: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    deleted_at: Optional[datetime] = None
