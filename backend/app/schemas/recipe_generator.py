from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field, field_validator

from app.schemas.nutrition import (
    RecipeNutritionSummary,
    SafetyEvaluationResult,
)


class RecipeGenerationRequest(BaseModel):
    """Client request for dynamic AI recipe generation."""
    available_ingredients: List[str] = Field(
        ...,
        min_length=1,
        max_length=25,
        description="List of ingredients currently available to the user (1 to 25 items)."
    )
    pantry_staples_available: bool = Field(
        default=True,
        description="Whether common pantry staples (salt, water, common spices, basic cooking oil) are assumed available."
    )
    max_cooking_time_minutes: Optional[int] = Field(
        None,
        ge=5,
        le=180,
        description="Optional maximum total cooking + prep time in minutes (5 to 180)."
    )
    target_servings: int = Field(
        default=2,
        ge=1,
        le=12,
        description="Target number of servings (1 to 12)."
    )
    budget_tier: Optional[str] = Field(
        default="moderate",
        description="Budget preference: 'budget', 'moderate', or 'flexible'."
    )
    meal_type: Optional[str] = Field(
        None,
        description="Meal category: 'breakfast', 'lunch', 'dinner', or 'snack'."
    )
    cuisine_preference: Optional[str] = Field(
        default="Indian",
        description="Culinary style, e.g. 'Indian', 'North Indian', 'South Indian', 'Continental'."
    )

    @field_validator("available_ingredients")
    @classmethod
    def validate_ingredients(cls, items: List[str]) -> List[str]:
        cleaned = [i.strip() for i in items if i and i.strip()]
        if not cleaned:
            raise ValueError("available_ingredients must contain at least one non-empty ingredient name.")
        return cleaned


class GeneratedIngredientRaw(BaseModel):
    """Raw ingredient proposed in the structured AI response."""
    name: str = Field(..., min_length=1)
    quantity: float = Field(..., gt=0, description="Amount required; strictly > 0.")
    unit: str = Field(..., min_length=1, description="Unit of measure (e.g. g, ml, cup, tbsp, piece).")
    preparation_state: str = Field(default="raw", description="'raw' (unprepared/dry) or 'cooked'.")
    is_available: bool = Field(default=True, description="True if from user's declared available list.")
    is_pantry_staple: bool = Field(default=False, description="True if assumed from pantry.")
    is_missing: bool = Field(default=False, description="True if needed but missing from available ingredients.")

    @field_validator("quantity")
    @classmethod
    def validate_positive(cls, v: float) -> float:
        if v <= 0:
            raise ValueError("Quantity must be strictly positive (> 0).")
        return v


class GeneratedRecipeRaw(BaseModel):
    """Raw structured output schema requested from the AI provider."""
    title: str = Field(..., min_length=1)
    description: str = Field(..., min_length=1)
    servings: int = Field(default=2, ge=1)
    prep_time_minutes: int = Field(default=10, ge=0)
    cook_time_minutes: int = Field(default=20, ge=0)
    ingredients: List[GeneratedIngredientRaw] = Field(..., min_length=1)
    instructions: List[str] = Field(..., min_length=1)
    pantry_staples_used: List[str] = Field(default_factory=list)
    missing_ingredients: List[str] = Field(default_factory=list)
    nutrition_explanation: Optional[str] = None
    estimated_cost_inr: Optional[str] = None


class RecipeIngredientItem(BaseModel):
    """Enriched ingredient item presented in the final API response."""
    name: str
    quantity: float
    unit: str
    gram_weight: Optional[float] = Field(
        default=None,
        ge=0,
        description="Gram weight if calibrated or reliably converted; None if uncalibrated/unresolved."
    )
    preparation_state: str
    is_available: bool
    is_pantry_staple: bool
    is_missing: bool
    in_catalog: bool = Field(
        ...,
        description="True if ingredient was resolved against verified USDA catalog; False if custom/uncataloged."
    )
    food_id: Optional[int] = None
    data_confidence: str = Field(
        ...,
        description="'verified' if from catalog, 'estimated' if uncataloged."
    )


class RecipeGenerationResponse(BaseModel):
    """Final, dual-phase validated recipe response returned to the client."""
    recipe_id: str = Field(..., description="Ephemeral UUID identifying this generated recipe.")
    title: str
    description: str
    servings: int
    prep_time_minutes: int
    cook_time_minutes: int
    total_time_minutes: int
    ingredients: List[RecipeIngredientItem]
    instructions: List[str]
    pantry_staples_used: List[str]
    missing_ingredients: List[str]
    unresolved_ingredients: List[str] = Field(
        default_factory=list,
        description="Ingredients with unknown catalog or safety metadata that require user clarification."
    )
    nutrition: RecipeNutritionSummary
    safety: SafetyEvaluationResult
    nutrition_explanation: Optional[str] = Field(
        default=None,
        description="Short plain-language explanation of how this recipe aligns with the user's goal and macros."
    )
    estimated_cost_inr: Optional[str] = Field(
        default=None,
        description="Approximate estimated ingredient cost tier/range in INR (marked as an estimate)."
    )
    ai_metadata: Dict[str, Any] = Field(
        ...,
        description="Generation metadata including model name, latency (ms), and provider."
    )
