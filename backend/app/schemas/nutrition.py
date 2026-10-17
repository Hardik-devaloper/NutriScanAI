from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator


class DataConfidence(str, Enum):
    VERIFIED = "verified"
    CALCULATED = "calculated"
    ESTIMATED = "estimated"


class SafetyStatus(str, Enum):
    SAFE = "safe"
    UNSAFE = "unsafe"
    UNRESOLVED = "unresolved"


class PreparationState(str, Enum):
    RAW = "raw"
    COOKED = "cooked"


class NutrientCompleteness(BaseModel):
    """
    Transparent record showing completeness status of a nutrient.
    Strictly preserves unknown nutrients without ever replacing them with zero.
    """
    known_subtotal: float = Field(
        ...,
        description="Sum of nutrient values from ingredients where the nutrient was explicitly verified/known."
    )
    is_complete: bool = Field(
        ...,
        description="True only if 100% of component ingredients had verified data for this nutrient."
    )
    missing_count: int = Field(
        ...,
        description="Count of ingredients that had unknown/NULL data for this nutrient."
    )
    missing_ingredient_names: List[str] = Field(
        default_factory=list,
        description="Names of ingredients where this nutrient is unknown."
    )


class IngredientQuantityInput(BaseModel):
    """Input specification for an ingredient in a recipe or meal."""
    food_id: Optional[int] = None
    name: str = Field(..., min_length=1, description="Ingredient name")
    quantity: float = Field(..., gt=0, description="Quantity consumed or required; must be positive (> 0)")
    unit: str = Field(..., min_length=1, description="Unit of measure (e.g. g, ml, cup, tbsp, medium)")
    preparation_state: str = Field(default="raw", description="'raw' (dry/unprepared) or 'cooked'")

    @field_validator("quantity")
    @classmethod
    def validate_positive_quantity(cls, v: float) -> float:
        if v <= 0:
            raise ValueError("Quantity must be strictly positive (> 0). Zero or negative amounts are rejected.")
        return v


class IngredientNutrientBreakdown(BaseModel):
    """Calculated nutritional values for a single ingredient portion."""
    food_id: Optional[int] = None
    name: str
    quantity: float
    unit: str
    gram_weight: float = Field(..., gt=0)
    preparation_state: str = "raw"
    data_confidence: str = DataConfidence.VERIFIED.value

    # Standard macros
    calories: float = Field(..., ge=0)
    protein: float = Field(..., ge=0)
    carbs: float = Field(..., ge=0)
    fat: float = Field(..., ge=0)

    # Optional micronutrients: NULL if unknown, never zeroed out
    fiber: Optional[float] = None
    sugar: Optional[float] = None
    sodium_mg: Optional[float] = None


class RecipeNutritionSummary(BaseModel):
    """
    Aggregated nutritional profile for a composite recipe or meal.
    Preserves NULL when any ingredient has an unknown value for that nutrient.
    """
    servings: int = Field(ge=1, default=1, description="Number of servings (>= 1)")
    total_weight_g: float = Field(..., ge=0)
    data_confidence: str = DataConfidence.CALCULATED.value

    # Total recipe macros
    calories: float = Field(..., ge=0)
    protein: float = Field(..., ge=0)
    carbs: float = Field(..., ge=0)
    fat: float = Field(..., ge=0)

    # Total recipe optional nutrients (NULL if ANY component ingredient is unknown)
    fiber: Optional[float] = None
    sugar: Optional[float] = None
    sodium_mg: Optional[float] = None

    # Completeness records for optional micronutrients
    fiber_completeness: NutrientCompleteness
    sugar_completeness: NutrientCompleteness
    sodium_completeness: NutrientCompleteness

    # Per-serving split
    per_serving_calories: float = Field(..., ge=0)
    per_serving_protein: float = Field(..., ge=0)
    per_serving_carbs: float = Field(..., ge=0)
    per_serving_fat: float = Field(..., ge=0)
    per_serving_fiber: Optional[float] = None
    per_serving_sugar: Optional[float] = None
    per_serving_sodium_mg: Optional[float] = None

    ingredients: List[IngredientNutrientBreakdown] = Field(default_factory=list)
    notes: List[str] = Field(default_factory=list)


class AllergenViolation(BaseModel):
    ingredient_name: str
    detected_allergen: str
    user_allergy: str
    matched_alias: str
    reason: str


class DietaryViolation(BaseModel):
    ingredient_name: str
    dietary_type: str
    user_preference: str
    reason: str


class HealthWarning(BaseModel):
    condition: str
    warning_type: str
    message: str
    disclaimer: str = (
        "General informational guidance only. Does not diagnose, prescribe treatment, "
        "or claim a meal is medically safe."
    )


class SubstitutionSuggestion(BaseModel):
    original_ingredient: str
    suggested_ingredient: str
    reason: str
    is_safe_for_user: bool
    revalidation_notes: str


class KetoAssessment(BaseModel):
    is_keto_friendly: bool
    net_carbs_per_serving: Optional[float] = None
    carb_calorie_percentage: Optional[float] = None
    assessment: str
    disclaimer: str = (
        "Estimated suitability assessment, not a guarantee. Individual ketogenic thresholds vary."
    )


class SafetyEvaluationResult(BaseModel):
    """
    Comprehensive safety evaluation result.
    Fails closed: is_safe is True ONLY if safety_status is SAFE.
    """
    safety_status: SafetyStatus
    is_safe: bool
    allergen_violations: List[AllergenViolation] = Field(default_factory=list)
    unresolved_allergens: List[str] = Field(default_factory=list)
    dietary_violations: List[DietaryViolation] = Field(default_factory=list)
    keto_assessment: Optional[KetoAssessment] = None
    health_warnings: List[HealthWarning] = Field(default_factory=list)
    safe_substitutions: List[SubstitutionSuggestion] = Field(default_factory=list)
    disclaimer: str = (
        "Never guaranteed allergen-free. Always check physical packaging, evaluate "
        "cross-contamination risks, and consult a qualified medical professional."
    )
