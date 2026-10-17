from datetime import datetime
from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator


class DietaryPreference(str, Enum):
    OMNIVORE = "omnivore"
    VEGETARIAN = "vegetarian"
    VEGAN = "vegan"
    EGGITARIAN = "eggitarian"
    PESCATARIAN = "pescatarian"
    KETO = "keto"
    OTHER = "other"


class ActivityLevel(str, Enum):
    SEDENTARY = "sedentary"
    LIGHTLY_ACTIVE = "lightly_active"
    MODERATELY_ACTIVE = "moderately_active"
    VERY_ACTIVE = "very_active"


class FitnessGoal(str, Enum):
    WEIGHT_LOSS = "weight_loss"
    MUSCLE_GAIN = "muscle_gain"
    MAINTENANCE = "maintenance"
    HEALTHY_LIFESTYLE = "healthy_lifestyle"


class Gender(str, Enum):
    MALE = "male"
    FEMALE = "female"
    OTHER = "other"
    PREFER_NOT_TO_SAY = "prefer_not_to_say"


def calculate_bmi(height_cm: float, weight_kg: float) -> Optional[float]:
    """Calculate Body Mass Index rounded to 1 decimal place."""
    if height_cm <= 0 or weight_kg <= 0:
        return None
    height_m = height_cm / 100.0
    return round(weight_kg / (height_m * height_m), 1)


def estimate_daily_calories(
    age: int,
    height_cm: float,
    weight_kg: float,
    gender: Optional[str],
    activity_level: str,
    fitness_goal: str,
) -> int:
    """
    Estimate daily calorie target using the standard Mifflin-St Jeor formula.
    Provides non-diagnostic informational target guidance only.
    """
    if gender == Gender.MALE.value:
        s = 5
    elif gender == Gender.FEMALE.value:
        s = -161
    else:
        s = -78

    bmr = (10.0 * weight_kg) + (6.25 * height_cm) - (5.0 * age) + s

    activity_multipliers = {
        ActivityLevel.SEDENTARY.value: 1.2,
        ActivityLevel.LIGHTLY_ACTIVE.value: 1.375,
        ActivityLevel.MODERATELY_ACTIVE.value: 1.55,
        ActivityLevel.VERY_ACTIVE.value: 1.725,
    }
    multiplier = activity_multipliers.get(activity_level, 1.375)
    tdee = bmr * multiplier

    goal_adjustments = {
        FitnessGoal.WEIGHT_LOSS.value: -500,
        FitnessGoal.MUSCLE_GAIN.value: 300,
        FitnessGoal.MAINTENANCE.value: 0,
        FitnessGoal.HEALTHY_LIFESTYLE.value: 0,
    }
    adjustment = goal_adjustments.get(fitness_goal, 0)
    target = round(tdee + adjustment)
    return max(1200, min(4500, target))


class ProfileCreateRequest(BaseModel):
    age: int = Field(ge=18, le=120, description="Adult age in years (18-120)")
    height_cm: float = Field(ge=50.0, le=260.0, description="Height in cm")
    weight_kg: float = Field(ge=20.0, le=400.0, description="Weight in kg")
    gender: Optional[Gender] = None
    dietary_preference: DietaryPreference
    activity_level: ActivityLevel
    fitness_goal: FitnessGoal
    allergies: List[str] = Field(default_factory=list)
    health_conditions: List[str] = Field(default_factory=list)
    health_data_consent: bool = False

    @model_validator(mode="after")
    def validate_health_consent(self) -> "ProfileCreateRequest":
        has_health_data = bool(self.allergies or self.health_conditions)
        if has_health_data and not self.health_data_consent:
            raise ValueError(
                "Explicit consent is required before saving optional allergy or health information."
            )
        return self


class ProfileUpdateRequest(BaseModel):
    age: Optional[int] = Field(None, ge=18, le=120)
    height_cm: Optional[float] = Field(None, ge=50.0, le=260.0)
    weight_kg: Optional[float] = Field(None, ge=20.0, le=400.0)
    gender: Optional[Gender] = None
    dietary_preference: Optional[DietaryPreference] = None
    activity_level: Optional[ActivityLevel] = None
    fitness_goal: Optional[FitnessGoal] = None
    allergies: Optional[List[str]] = None
    health_conditions: Optional[List[str]] = None
    health_data_consent: Optional[bool] = None

    @model_validator(mode="after")
    def validate_health_consent_on_update(self) -> "ProfileUpdateRequest":
        has_health_data = (
            (self.allergies is not None and len(self.allergies) > 0)
            or (self.health_conditions is not None and len(self.health_conditions) > 0)
        )
        if has_health_data and self.health_data_consent is False:
            raise ValueError(
                "Cannot provide allergy or health condition data while withdrawing or withholding consent."
            )
        return self


class ProfileReplaceRequest(BaseModel):
    age: int = Field(ge=18, le=120)
    height_cm: float = Field(ge=50.0, le=260.0)
    weight_kg: float = Field(ge=20.0, le=400.0)
    gender: Optional[Gender] = None
    dietary_preference: DietaryPreference
    activity_level: ActivityLevel
    fitness_goal: FitnessGoal
    allergies: List[str] = Field(default_factory=list)
    health_conditions: List[str] = Field(default_factory=list)
    health_data_consent: bool = False

    @model_validator(mode="after")
    def validate_health_consent(self) -> "ProfileReplaceRequest":
        has_health_data = bool(self.allergies or self.health_conditions)
        if has_health_data and not self.health_data_consent:
            raise ValueError(
                "Explicit consent is required before saving optional allergy or health information."
            )
        return self


class ProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    age: int
    height_cm: float
    weight_kg: float
    gender: Optional[str] = None
    dietary_preference: str
    activity_level: str
    fitness_goal: str
    allergies: List[str]
    health_conditions: List[str]
    health_data_consent: bool
    health_data_consent_at: Optional[datetime] = None
    onboarding_completed: bool
    bmi: Optional[float] = None
    estimated_daily_calories: Optional[int] = None
    created_at: datetime
    updated_at: datetime
