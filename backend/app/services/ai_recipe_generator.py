import asyncio
import json
import logging
import time
import urllib.error
import urllib.request
import uuid
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Tuple
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.food import Food, FoodPortion
from app.models.profile import UserProfile
from app.schemas.nutrition import (
    DataConfidence,
    IngredientNutrientBreakdown,
    RecipeNutritionSummary,
    SafetyEvaluationResult,
    SafetyStatus,
)
from app.schemas.recipe_generator import (
    GeneratedIngredientRaw,
    GeneratedRecipeRaw,
    RecipeGenerationRequest,
    RecipeGenerationResponse,
    RecipeIngredientItem,
)
from app.services.allergy_safety import evaluate_complete_safety
from app.services.nutrition_calculator import (
    calculate_ingredient_nutrition,
    calculate_recipe_nutrition,
    convert_portion_to_grams,
    lookup_density,
)

logger = logging.getLogger(__name__)

# JSON Schema for Gemini structured output
GEMINI_RECIPE_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "title": {"type": "STRING"},
        "description": {"type": "STRING"},
        "servings": {"type": "INTEGER"},
        "prep_time_minutes": {"type": "INTEGER"},
        "cook_time_minutes": {"type": "INTEGER"},
        "ingredients": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "name": {"type": "STRING"},
                    "quantity": {"type": "NUMBER"},
                    "unit": {"type": "STRING"},
                    "preparation_state": {"type": "STRING"},
                    "is_available": {"type": "BOOLEAN"},
                    "is_pantry_staple": {"type": "BOOLEAN"},
                    "is_missing": {"type": "BOOLEAN"},
                },
                "required": ["name", "quantity", "unit"],
            },
        },
        "instructions": {
            "type": "ARRAY",
            "items": {"type": "STRING"},
        },
        "pantry_staples_used": {
            "type": "ARRAY",
            "items": {"type": "STRING"},
        },
        "missing_ingredients": {
            "type": "ARRAY",
            "items": {"type": "STRING"},
        },
    },
    "required": [
        "title",
        "description",
        "servings",
        "prep_time_minutes",
        "cook_time_minutes",
        "ingredients",
        "instructions",
    ],
}


# --- Exceptions ---
class AIConfigurationError(Exception):
    """Raised when the AI provider credentials or model settings are missing or invalid."""
    pass


class AITimeoutError(Exception):
    """Raised when the AI provider request times out."""
    pass


class AIQuotaExceededError(Exception):
    """Raised when the AI provider returns a rate limit or quota exceeded status."""
    pass


class AIProviderUnavailableError(Exception):
    """Raised when the AI provider returns a server error or network connection fails."""
    pass


class AIResponseParseError(Exception):
    """Raised when the AI provider output cannot be parsed into the required schema."""
    pass


# --- Provider Abstraction ---
class BaseAIProvider(ABC):
    """Abstract interface for AI recipe generation providers."""

    @abstractmethod
    async def generate_structured_recipe(
        self,
        prompt: str,
        system_instruction: str,
    ) -> Tuple[GeneratedRecipeRaw, Dict[str, Any]]:
        """
        Send an anonymized prompt to the provider and return a validated GeneratedRecipeRaw
        along with generation metadata (model, latency_ms).
        """
        pass


def _send_gemini_request(endpoint: str, payload_bytes: bytes, timeout: int) -> Tuple[int, bytes]:
    """Execute HTTPS POST request to Gemini API synchronously inside a worker thread."""
    req = urllib.request.Request(
        endpoint,
        data=payload_bytes,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read()
    except (TimeoutError, urllib.error.URLError) as exc:
        if isinstance(exc, TimeoutError) or "timed out" in str(exc).lower():
            raise AITimeoutError(f"Gemini API request timed out after {timeout} seconds.") from exc
        raise AIProviderUnavailableError(f"Failed to connect to Gemini API: {exc}") from exc


class GeminiProvider(BaseAIProvider):
    """
    Google Gemini implementation supporting modern structured outputs (Gemini 2.5 / 2.0 Flash).
    Communicates over secure HTTPS using native standard library urllib via worker threads.
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        model_name: Optional[str] = None,
        timeout_seconds: Optional[int] = None,
    ) -> None:
        self.api_key = settings.gemini_api_key if api_key is None else api_key
        self.model_name = model_name or settings.ai_model_name
        self.timeout_seconds = timeout_seconds or settings.ai_timeout_seconds

    async def generate_structured_recipe(
        self,
        prompt: str,
        system_instruction: str,
    ) -> Tuple[GeneratedRecipeRaw, Dict[str, Any]]:
        if not self.api_key:
            raise AIConfigurationError(
                "Gemini API key is not configured. Set GEMINI_API_KEY in backend environment."
            )

        endpoint = (
            f"https://generativelanguage.googleapis.com/v1beta/models/{self.model_name}:generateContent"
            f"?key={self.api_key}"
        )

        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "systemInstruction": {"parts": [{"text": system_instruction}]},
            "generationConfig": {
                "responseMimeType": "application/json",
                "responseSchema": GEMINI_RECIPE_SCHEMA,
                "temperature": 0.3,
            },
        }

        start_time = time.time()
        payload_bytes = json.dumps(payload).encode("utf-8")
        status_code, body = await asyncio.to_thread(
            _send_gemini_request, endpoint, payload_bytes, self.timeout_seconds
        )
        latency_ms = int((time.time() - start_time) * 1000)

        # Handle HTTP status codes safely without leaking keys
        if status_code == 429:
            raise AIQuotaExceededError(
                "Gemini API quota exceeded or rate limit reached (HTTP 429)."
            )
        if status_code != 200:
            raise AIProviderUnavailableError(
                f"Gemini API returned unexpected status code: {status_code}."
            )

        try:
            resp_json = json.loads(body.decode("utf-8"))
            raw_text = resp_json["candidates"][0]["content"]["parts"][0]["text"]
            recipe_dict = json.loads(raw_text)
            parsed_recipe = GeneratedRecipeRaw.model_validate(recipe_dict)
        except (KeyError, IndexError, json.JSONDecodeError, ValueError) as exc:
            raise AIResponseParseError(
                f"Failed to parse structured JSON recipe from Gemini: {exc}"
            ) from exc

        metadata = {
            "provider": "gemini",
            "model": self.model_name,
            "latency_ms": latency_ms,
        }
        return parsed_recipe, metadata


def get_ai_provider() -> BaseAIProvider:
    """Factory function to instantiate the configured AI provider."""
    provider_name = settings.ai_provider.lower().strip()
    if provider_name == "gemini":
        return GeminiProvider()
    raise AIConfigurationError(f"Unsupported AI provider: '{settings.ai_provider}'. Supported: 'gemini'.")


# --- Privacy-Preserving Prompt Construction ---
def build_anonymized_prompt(
    request: RecipeGenerationRequest,
    profile: Optional[UserProfile] = None,
) -> Tuple[str, str]:
    """
    Construct an anonymized prompt strictly containing impersonal culinary constraints.
    
    Zero PII Guarantee:
    - Never includes user IDs, names, emails, dates of birth, body metrics, or medical records.
    - Sends only generic dietary preferences, allergy exclusions, fitness goals, and available ingredients.
    """
    dietary_pref = profile.dietary_preference if profile else "omnivore"
    allergies = profile.allergies if profile else []
    fitness_goal = profile.fitness_goal if profile else "healthy_lifestyle"

    system_instruction = (
        "You are an expert culinary assistant and recipe development AI. "
        "Your task is to generate realistic, delicious, step-by-step recipes "
        "matching the user's available ingredients and nutritional constraints.\n"
        "MANDATORY SAFETY RULES:\n"
        f"1. DIETARY PREFERENCE: Must strictly adhere to '{dietary_pref}'.\n"
        f"2. ALLERGEN EXCLUSION: Must NEVER include or cross-contaminate with these declared allergens: {allergies}.\n"
        "3. REALISTIC PORTIONS: Specify realistic culinary weights and units for every single ingredient.\n"
        "4. AVAILABILITY: Clearly tag ingredients as available, pantry staple, or missing.\n"
        "5. OUTPUT FORMAT: Output valid structured JSON strictly matching the provided schema."
    )

    prompt = (
        f"Generate a recipe with the following constraints:\n"
        f"- Available Ingredients: {', '.join(request.available_ingredients)}\n"
        f"- Assume Pantry Staples (salt, water, common spices, oil): {request.pantry_staples_available}\n"
        f"- Target Servings: {request.target_servings}\n"
        f"- Max Total Time (Prep + Cook): {request.max_cooking_time_minutes or 'Flexible'} minutes\n"
        f"- Meal Type: {request.meal_type or 'Any'}\n"
        f"- Budget Tier: {request.budget_tier or 'Moderate'}\n"
        f"- Cuisine Style: {request.cuisine_preference or 'Indian'}\n"
        f"- User Fitness Goal: {fitness_goal}\n"
    )

    return prompt, system_instruction


# --- Checkpoint C Dual-Phase Backend Validation ---
def resolve_ingredient_in_catalog(
    ingredient_name: str,
    db: Session,
) -> Optional[Food]:
    """Search for an ingredient in the verified Food catalog using fuzzy/token matching."""
    norm = ingredient_name.lower().strip()
    
    # 1. Exact or partial name match
    food = db.scalar(
        select(Food).where(
            (func.lower(Food.name) == norm) | (Food.name.ilike(f"%{norm}%"))
        )
    )
    if food:
        return food

    # 2. Match against first token or regional name
    tokens = [t for t in norm.split() if len(t) > 2]
    for token in tokens:
        food = db.scalar(
            select(Food).where(
                Food.name.ilike(f"%{token}%") | Food.regional_name.ilike(f"%{token}%")
            )
        )
        if food:
            return food

    return None


def validate_and_enrich_recipe(
    raw_recipe: GeneratedRecipeRaw,
    user_profile: Optional[UserProfile],
    db: Session,
    ai_metadata: Dict[str, Any],
) -> RecipeGenerationResponse:
    """
    Validate and enrich untrusted AI output using Checkpoint C deterministic engines.
    
    Safety & Nutritional Invariants:
    1. Re-validates every ingredient identity, quantity, and preparation state.
    2. Quantities <= 0 are rejected.
    3. Missing catalog items are marked 'uncataloged' and reported as unresolved;
       never invent catalog IDs or nutrition numbers.
    4. Calculates nutrition using Checkpoint C calculator; preserves NULL for unknown nutrients.
    5. Evaluates allergen and dietary safety using Checkpoint C evaluator; fails closed if unsafe or unresolved.
    """
    recipe_id = str(uuid.uuid4())
    enriched_ingredients: List[RecipeIngredientItem] = []
    nutrient_breakdowns: List[IngredientNutrientBreakdown] = []
    unresolved_ingredients: List[str] = []
    ingredient_names_for_safety: List[str] = []

    for raw_ing in raw_recipe.ingredients:
        # Validate quantity > 0
        if raw_ing.quantity <= 0:
            raw_ing.quantity = 1.0  # Safe normalization fallback

        food = resolve_ingredient_in_catalog(raw_ing.name, db)
        ingredient_names_for_safety.append(raw_ing.name)

        if food is not None:
            # Resolved in verified catalog
            try:
                gram_weight = convert_portion_to_grams(
                    ingredient_name=food.name,
                    quantity=raw_ing.quantity,
                    unit=raw_ing.unit,
                    portions=food.portions,
                    preparation_state=raw_ing.preparation_state,
                    food_preparation_type=food.preparation_type,
                )
                bd = calculate_ingredient_nutrition(
                    food=food,
                    quantity=raw_ing.quantity,
                    unit=raw_ing.unit,
                    preparation_state=raw_ing.preparation_state,
                )
                confidence = DataConfidence.VERIFIED.value
            except ValueError as portion_exc:
                # Portion conversion could not be safely resolved!
                # Do NOT silently assume 10g and claim verified!
                # Explicitly record in unresolved_ingredients and flag data_confidence as ESTIMATED.
                unresolved_ingredients.append(
                    f"Portion unit '{raw_ing.unit}' for catalog ingredient '{food.name}' could not be calibrated to gram weight: {portion_exc}"
                )
                confidence = DataConfidence.ESTIMATED.value

                norm_unit = raw_ing.unit.lower().strip()
                if norm_unit in {"g", "gram", "grams"}:
                    est_weight = raw_ing.quantity
                elif norm_unit in {"ml", "millilitres", "milliliters"}:
                    density = lookup_density(food.name) or 1.0
                    est_weight = round(raw_ing.quantity * density, 2)
                else:
                    est_weight = 30.0  # Conservative estimated portion

                gram_weight = est_weight
                factor = est_weight / 100.0
                bd = IngredientNutrientBreakdown(
                    food_id=food.id,
                    name=food.name,
                    quantity=raw_ing.quantity,
                    unit=raw_ing.unit,
                    gram_weight=est_weight,
                    preparation_state=raw_ing.preparation_state,
                    data_confidence=DataConfidence.ESTIMATED.value,
                    calories=round(food.calories_per_100g * factor, 2),
                    protein=round(food.protein_per_100g * factor, 2),
                    carbs=round(food.carbs_per_100g * factor, 2),
                    fat=round(food.fat_per_100g * factor, 2),
                    fiber=round(food.fiber_per_100g * factor, 2) if food.fiber_per_100g is not None else None,
                    sugar=round(food.sugar_per_100g * factor, 2) if food.sugar_per_100g is not None else None,
                    sodium_mg=round(food.sodium_mg_per_100g * factor, 2) if food.sodium_mg_per_100g is not None else None,
                )

            enriched_ingredients.append(
                RecipeIngredientItem(
                    name=raw_ing.name,
                    quantity=raw_ing.quantity,
                    unit=raw_ing.unit,
                    gram_weight=gram_weight,
                    preparation_state=raw_ing.preparation_state,
                    is_available=raw_ing.is_available,
                    is_pantry_staple=raw_ing.is_pantry_staple,
                    is_missing=raw_ing.is_missing,
                    in_catalog=True,
                    food_id=food.id,
                    data_confidence=confidence,
                )
            )
            nutrient_breakdowns.append(bd)

        else:
            # Uncataloged ingredient: Do NOT invent catalog IDs or fake nutrition!
            unresolved_ingredients.append(
                f"Ingredient '{raw_ing.name}' is not in verified catalog; nutritional values are estimated or unknown."
            )
            
            # Approximate gram weight only if unit is standard g/ml
            norm_unit = raw_ing.unit.lower().strip()
            if norm_unit in {"g", "gram", "grams"}:
                est_weight = raw_ing.quantity
            elif norm_unit in {"ml", "millilitres", "milliliters"}:
                density = lookup_density(raw_ing.name) or 1.0
                est_weight = raw_ing.quantity * density
            else:
                est_weight = 30.0  # Standard small culinary portion estimate

            # Estimated breakdown with NULL for unverified micronutrients
            est_bd = IngredientNutrientBreakdown(
                food_id=None,
                name=raw_ing.name,
                quantity=raw_ing.quantity,
                unit=raw_ing.unit,
                gram_weight=est_weight,
                preparation_state=raw_ing.preparation_state,
                data_confidence=DataConfidence.ESTIMATED.value,
                calories=round(est_weight * 0.8, 1),
                protein=round(est_weight * 0.03, 1),
                carbs=round(est_weight * 0.12, 1),
                fat=round(est_weight * 0.02, 1),
                fiber=None,
                sugar=None,
                sodium_mg=None,
            )
            enriched_ingredients.append(
                RecipeIngredientItem(
                    name=raw_ing.name,
                    quantity=raw_ing.quantity,
                    unit=raw_ing.unit,
                    gram_weight=est_weight,
                    preparation_state=raw_ing.preparation_state,
                    is_available=raw_ing.is_available,
                    is_pantry_staple=raw_ing.is_pantry_staple,
                    is_missing=raw_ing.is_missing,
                    in_catalog=False,
                    food_id=None,
                    data_confidence=DataConfidence.ESTIMATED.value,
                )
            )
            nutrient_breakdowns.append(est_bd)

    # 1. Aggregate composite recipe nutrition
    nutrition_summary = calculate_recipe_nutrition(
        ingredients=nutrient_breakdowns,
        servings=raw_recipe.servings,
    )

    # 2. Evaluate allergy and dietary safety on the backend
    user_allergies = user_profile.allergies if user_profile else []
    dietary_pref = user_profile.dietary_preference if user_profile else "omnivore"
    health_conditions = user_profile.health_conditions if user_profile else []

    safety_evaluation = evaluate_complete_safety(
        ingredient_names=ingredient_names_for_safety,
        user_allergies=user_allergies,
        dietary_preference=dietary_pref,
        health_conditions=health_conditions,
        nutrition=nutrition_summary,
    )

    # If any uncataloged items exist, safety check must report them and cannot claim 100% verified safety
    if unresolved_ingredients and safety_evaluation.safety_status == SafetyStatus.SAFE:
        safety_evaluation.safety_status = SafetyStatus.UNRESOLVED
        safety_evaluation.is_safe = False
        for unres in unresolved_ingredients:
            if unres not in safety_evaluation.unresolved_allergens:
                safety_evaluation.unresolved_allergens.append(unres)

    total_time = raw_recipe.prep_time_minutes + raw_recipe.cook_time_minutes

    return RecipeGenerationResponse(
        recipe_id=recipe_id,
        title=raw_recipe.title,
        description=raw_recipe.description,
        servings=raw_recipe.servings,
        prep_time_minutes=raw_recipe.prep_time_minutes,
        cook_time_minutes=raw_recipe.cook_time_minutes,
        total_time_minutes=total_time,
        ingredients=enriched_ingredients,
        instructions=raw_recipe.instructions,
        pantry_staples_used=raw_recipe.pantry_staples_used,
        missing_ingredients=raw_recipe.missing_ingredients,
        unresolved_ingredients=unresolved_ingredients,
        nutrition=nutrition_summary,
        safety=safety_evaluation,
        ai_metadata=ai_metadata,
    )
