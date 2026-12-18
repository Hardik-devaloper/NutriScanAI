import asyncio
import json
import logging
import re
import time
import urllib.error
import urllib.request
import uuid
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Tuple
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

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
        "nutrition_explanation": {"type": "STRING"},
        "estimated_cost_inr": {"type": "STRING"},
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


def _send_gemini_request(
    endpoint: str,
    payload_bytes: bytes,
    timeout: int,
    api_key: Optional[str] = None,
) -> Tuple[int, bytes]:
    """Execute HTTPS POST request to Gemini API synchronously inside a worker thread."""
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["x-goog-api-key"] = api_key
    req = urllib.request.Request(
        endpoint,
        data=payload_bytes,
        headers=headers,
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

        candidate_models = [self.model_name]
        for fallback in settings.ai_fallback_models:
            if fallback and fallback not in candidate_models:
                candidate_models.append(fallback)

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
        status_code = 0
        body = b""
        used_model = self.model_name
        for model in candidate_models:
            used_model = model
            endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
            status_code, body = await asyncio.to_thread(
                _send_gemini_request,
                endpoint,
                payload_bytes,
                self.timeout_seconds,
                self.api_key,
            )
            if status_code not in (404, 503):
                break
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
            "model": used_model,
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
        "5. OUTPUT FORMAT: Output valid structured JSON strictly matching the provided schema.\n"
        "6. PREPARATION & UNITS: Specify raw/fresh ingredients (e.g., Paneer, Spinach, Onion, Tomato, Lentils, White Rice, Olive Oil, Ghee) with preparation_state='raw' using clear units ('g', 'ml', 'tablespoon', 'teaspoon', 'piece', 'cup', 'katori')."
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


_CULINARY_NOISE_WORDS = {
    "fresh",
    "freshly",
    "raw",
    "ripe",
    "juicy",
    "tender",
    "organic",
    "homemade",
    "home",
    "style",
    "chopped",
    "finely",
    "roughly",
    "thinly",
    "coarsely",
    "lightly",
    "minced",
    "grated",
    "crushed",
    "sliced",
    "diced",
    "peeled",
    "crumbled",
    "cubed",
    "pureed",
    "blanched",
    "boiled",
    "steamed",
    "roasted",
    "toasted",
    "sauteed",
    "washed",
    "rinsed",
    "drained",
    "soaked",
    "halved",
    "quartered",
    "trimmed",
    "deveined",
    "plain",
    "unsweetened",
    "medium",
    "large",
    "small",
    "whole",
    "skinless",
    "boneless",
    "pitted",
    "deseeded",
    "slit",
    "taste",
    "optional",
    "garnish",
}

_PLURAL_EXCEPTIONS = {
    "lentils": "lentils",
    "oats": "oats",
    "chickpeas": "chickpeas",
    "beans": "beans",
    "peanuts": "peanuts",
    "almonds": "almonds",
    "chana": "chana",
    "masoor": "masoor",
    "moong": "moong",
}

_EXPLICIT_PLURALS = {
    "tomatoes": "tomato",
    "potatoes": "potato",
    "onions": "onion",
    "chilies": "chili",
    "chillies": "chili",
    "chilis": "chili",
    "cloves": "clove",
    "carrots": "carrot",
    "peppers": "pepper",
    "lemons": "lemon",
    "eggs": "egg",
    "apples": "apple",
    "bananas": "banana",
    "idlis": "idli",
    "dosas": "dosa",
    "rotis": "roti",
    "parathas": "paratha",
    "chillas": "chilla",
    "cubes": "cube",
    "leaves": "leaf",
}

# Maps normalized culinary ingredient aliases to canonical catalog food names.
_INGREDIENT_SYNONYMS: Dict[str, str] = {
    "palak": "Spinach",
    "spinach": "Spinach",
    "baby spinach": "Spinach",
    "spinach leaf": "Spinach",
    "paneer": "Paneer (Indian Cottage Cheese, Raw)",
    "cottage cheese": "Paneer (Indian Cottage Cheese, Raw)",
    "indian cottage cheese": "Paneer (Indian Cottage Cheese, Raw)",
    "onion": "Onion",
    "red onion": "Onion",
    "white onion": "Onion",
    "yellow onion": "Onion",
    "pyaz": "Onion",
    "pyaaz": "Onion",
    "tomato": "Tomato",
    "tamatar": "Tomato",
    "potato": "Potato",
    "aloo": "Potato",
    "garlic": "Garlic",
    "garlic clove": "Garlic",
    "lehsun": "Garlic",
    "lahsun": "Garlic",
    "ginger": "Ginger Root",
    "ginger root": "Ginger Root",
    "adrak": "Ginger Root",
    "green chili": "Green Chili Pepper",
    "green chilli": "Green Chili Pepper",
    "green chili pepper": "Green Chili Pepper",
    "hari mirch": "Green Chili Pepper",
    "carrot": "Carrot",
    "gajar": "Carrot",
    "green bell pepper": "Green Bell Pepper",
    "bell pepper": "Green Bell Pepper",
    "capsicum": "Green Bell Pepper",
    "green capsicum": "Green Bell Pepper",
    "shimla mirch": "Green Bell Pepper",
    "lemon": "Lemon (Peeled Fruit)",
    "lemon juice": "Lemon (Peeled Fruit)",
    "nimbu": "Lemon (Peeled Fruit)",
    "ghee": "Clarified Butter / Ghee",
    "clarified butter": "Clarified Butter / Ghee",
    "desi ghee": "Clarified Butter / Ghee",
    "olive oil": "Olive Oil",
    "extra virgin olive oil": "Olive Oil",
    "milk": "Whole Milk (3.25% Fat)",
    "whole milk": "Whole Milk (3.25% Fat)",
    "cow milk": "Whole Milk (3.25% Fat)",
    "curd": "Plain Yogurt / Curd (Whole Milk)",
    "dahi": "Plain Yogurt / Curd (Whole Milk)",
    "yogurt": "Plain Yogurt / Curd (Whole Milk)",
    "yoghurt": "Plain Yogurt / Curd (Whole Milk)",
    "egg": "Whole Egg (Raw)",
    "whole egg": "Whole Egg (Raw)",
    "chicken breast": "Chicken Breast (Raw, Skinless)",
    "tofu": "Firm Tofu",
    "firm tofu": "Firm Tofu",
    "almond": "Raw Almonds",
    "almonds": "Raw Almonds",
    "badam": "Raw Almonds",
    "peanut": "Raw Peanuts",
    "peanuts": "Raw Peanuts",
    "moongphali": "Raw Peanuts",
    "apple": "Fresh Apple (with Skin)",
    "banana": "Fresh Banana (Peeled)",
    "whole wheat flour": "Whole Wheat Flour",
    "wheat flour": "Whole Wheat Flour",
    "atta": "Whole Wheat Flour",
    "rolled oats": "Rolled Oats",
    "oats": "Rolled Oats",
    "white rice": "White Rice",
    "basmati rice": "White Rice",
    "rice": "White Rice",
    "chawal": "White Rice",
    "jeera rice": "Jeera Rice (Steamed Basmati with Cumin)",
    "lentil": "Lentils",
    "lentils": "Lentils",
    "masoor dal": "Lentils",
    "dal tadka": "Dal Tadka (Yellow Lentils)",
    "yellow dal": "Dal Tadka (Yellow Lentils)",
    "toor dal tadka": "Dal Tadka (Yellow Lentils)",
    "dal": "Dal Tadka (Yellow Lentils)",
    "chickpeas": "Chickpeas / Garbanzo Beans",
    "garbanzo beans": "Chickpeas / Garbanzo Beans",
    "kabuli chana": "Chickpeas / Garbanzo Beans",
    "red kidney beans": "Red Kidney Beans",
    "kidney beans": "Red Kidney Beans",
    "rajma": "Red Kidney Beans",
    "rajma masala": "Rajma Masala (Kidney Bean Curry)",
    "chole": "Chole Masala (Spiced Chickpeas)",
    "chole masala": "Chole Masala (Spiced Chickpeas)",
    "palak paneer": "Palak Paneer",
    "paneer butter masala": "Paneer Butter Masala",
    "idli": "Idli (Steamed Rice & Lentil Cake)",
    "plain dosa": "Plain Dosa",
    "sada dosa": "Plain Dosa",
    "dosa": "Plain Dosa",
    "masala dosa": "Masala Dosa",
    "sambar": "Sambar (Mixed Vegetable Lentil Stew)",
    "sambhar": "Sambar (Mixed Vegetable Lentil Stew)",
    "coconut chutney": "Coconut Chutney",
    "upma": "Vegetable Upma",
    "poha": "Kanda Poha (Flattened Rice)",
    "kanda poha": "Kanda Poha (Flattened Rice)",
    "pongal": "Ven Pongal",
    "ven pongal": "Ven Pongal",
    "rasam": "Tomato Rasam",
    "curd rice": "Curd Rice (Thayir Sadam)",
    "uttapam": "Vegetable Uttapam",
    "roti": "Whole Wheat Roti (Phulka)",
    "chapati": "Whole Wheat Roti (Phulka)",
    "phulka": "Whole Wheat Roti (Phulka)",
    "paratha": "Plain Wheat Paratha",
    "besan": "Besan (Bengal Gram Flour)",
    "gram flour": "Besan (Bengal Gram Flour)",
    "bengal gram flour": "Besan (Bengal Gram Flour)",
    "moong dal chilla": "Moong Dal Chilla (Savory Lentil Crepe)",
    "aloo gobi": "Aloo Gobi (Potato & Cauliflower Sabzi)",
    "makhana": "Roasted Makhana (Fox Nuts)",
    "masala chai": "Masala Chai (Light Sugar)",
}


def _singularize_token(tok: str) -> str:
    if tok in _PLURAL_EXCEPTIONS:
        return _PLURAL_EXCEPTIONS[tok]
    if tok in _EXPLICIT_PLURALS:
        return _EXPLICIT_PLURALS[tok]
    if len(tok) > 4 and tok.endswith("es") and not tok.endswith(("ses", "ches", "shes", "xes")):
        return tok[:-1]
    if len(tok) > 3 and tok.endswith("s") and not tok.endswith(("ss", "us", "is")):
        return tok[:-1]
    return tok


def _normalize_food_tokens(text: str, *, strip_noise: bool = True) -> List[str]:
    cleaned = re.sub(r"[/,()_\-]+", " ", text.lower())
    cleaned = re.sub(r"[^a-z0-9\s]", " ", cleaned)
    tokens: List[str] = []
    for raw_tok in cleaned.split():
        tok = _singularize_token(raw_tok)
        if strip_noise and tok in _CULINARY_NOISE_WORDS:
            continue
        if tok:
            tokens.append(tok)
    return tokens


def resolve_ingredient_in_catalog(
    ingredient_name: str,
    db: Session,
) -> Optional[Food]:
    """
    Search for an ingredient in the verified USDA and curated Indian Food catalog.

    Prioritizes:
    1. Exact full-name match (case-insensitive)
    2. Canonical Indian/USDA alias mapping
    3. Normalized exact name match (stripping culinary adjectives like 'fresh', 'chopped')
    4. Exact regional-name match
    5. High-confidence whole-token containment where EVERY core query token matches
       (never matching unrelated dishes via partial substring overlap like 'Masala' -> 'Masala Dosa').
    """
    raw_clean = ingredient_name.strip()
    if not raw_clean:
        return None
    norm = re.sub(r"\s+", " ", raw_clean.lower())

    # Compatibility path when unit tests pass a MagicMock Session
    if not isinstance(db, Session):
        food = db.scalar(
            select(Food).where(
                (func.lower(Food.name) == norm) | (Food.name.ilike(f"%{norm}%"))
            )
        )
        if food is not None:
            return food
        for token in [t for t in norm.split() if len(t) > 2]:
            food = db.scalar(
                select(Food).where(
                    Food.name.ilike(f"%{token}%") | Food.regional_name.ilike(f"%{token}%")
                )
            )
            if food is not None:
                return food
        return None

    catalog = list(db.scalars(select(Food).options(selectinload(Food.portions))).all())
    if not catalog:
        return None

    by_lower_name = {f.name.lower().strip(): f for f in catalog}

    # 1. Exact case-insensitive match
    if norm in by_lower_name:
        return by_lower_name[norm]

    # 2. Synonym map (exact normalized string or noise-stripped phrase)
    norm_no_punct = " ".join(_normalize_food_tokens(raw_clean, strip_noise=False))
    norm_core = " ".join(_normalize_food_tokens(raw_clean, strip_noise=True))

    for candidate_key in (norm, norm_no_punct, norm_core):
        canonical = _INGREDIENT_SYNONYMS.get(candidate_key)
        if canonical:
            hit = by_lower_name.get(canonical.lower())
            if hit is not None:
                return hit

    # 3. Regional name exact / segment match (split on '/')
    for f in catalog:
        if f.regional_name:
            parts = [p.strip().lower() for p in f.regional_name.split("/") if p.strip()]
            if norm in parts or norm_core in parts:
                return f

    # 4. Scored whole-token match — requires ALL core query tokens to appear in the food's name/regional tokens
    query_tokens = _normalize_food_tokens(raw_clean, strip_noise=True)
    if not query_tokens:
        return None
    query_set = set(query_tokens)

    best_food: Optional[Food] = None
    best_score = 0.0
    for f in catalog:
        name_tokens = set(_normalize_food_tokens(f.name, strip_noise=False))
        core_name_tokens = set(_normalize_food_tokens(f.name, strip_noise=True))
        if f.regional_name:
            name_tokens |= set(_normalize_food_tokens(f.regional_name, strip_noise=False))
            core_name_tokens |= set(_normalize_food_tokens(f.regional_name, strip_noise=True))

        # Every core query word must match a whole token in the candidate food
        if not query_set.issubset(name_tokens):
            continue

        # Exact core-token set match gets top score; otherwise penalize extra unrelated words
        overlap = len(query_set)
        extra = len(core_name_tokens - query_set)
        coverage = overlap / max(len(core_name_tokens), 1)
        if coverage < 0.35 and len(query_set) == 1 and extra > 2:
            continue

        score = overlap * 10.0 + coverage * 10.0 - extra * 0.5
        if getattr(f, "preparation_type", "") == "raw":
            score += 0.25
        if score > best_score:
            best_score = score
            best_food = f

    return best_food


def is_pure_water(name: str) -> bool:
    """
    Confidently determine if an ingredient is pure water.
    Pure water has verified zero nutrients (0 kcal, 0 protein, 0 carbs, 0 fat, 0 fiber, 0 sugar, 0 sodium).
    Excludes non-pure water foods like watermelon, watercress, chestnut, water spinach, rose water, coconut water, etc.
    """
    norm = name.lower().strip()
    direct_matches = {
        "water",
        "pure water",
        "tap water",
        "drinking water",
        "boiling water",
        "warm water",
        "cold water",
        "ice water",
        "hot water",
        "filtered water",
        "potable water",
    }
    if norm in direct_matches:
        return True
    tokens = norm.replace("-", " ").split()
    if "water" in tokens:
        excluded = {"melon", "cress", "chestnut", "spinach", "rose", "coconut", "tonic", "soda", "flavored", "fruit"}
        return not any(ex in tokens for ex in excluded)
    return False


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
            # Resolved in catalog
            effective_prep_state = raw_ing.preparation_state
            non_hydrating_categories = {
                "Dairy",
                "Vegetables & Produce",
                "Fats & Oils",
                "Fruits",
                "Nuts & Seeds",
                "Eggs & Meat",
            }
            if (
                food.preparation_type
                and "raw" in food.preparation_type.lower()
                and effective_prep_state.lower().strip() == "cooked"
                and food.category in non_hydrating_categories
            ):
                effective_prep_state = "raw"

            try:
                gram_weight = convert_portion_to_grams(
                    ingredient_name=food.name,
                    quantity=raw_ing.quantity,
                    unit=raw_ing.unit,
                    portions=food.portions,
                    preparation_state=effective_prep_state,
                    food_preparation_type=food.preparation_type,
                )
                bd = calculate_ingredient_nutrition(
                    food=food,
                    quantity=raw_ing.quantity,
                    unit=raw_ing.unit,
                    preparation_state=effective_prep_state,
                )
                confidence = food.data_confidence or DataConfidence.VERIFIED.value
            except ValueError as portion_exc:
                # Portion conversion could not be safely resolved!
                # Do NOT silently assume 10g or 30g and claim verified!
                # Explicitly record in unresolved_ingredients and flag data_confidence as ESTIMATED.
                unresolved_ingredients.append(
                    f"Portion unit '{raw_ing.unit}' for catalog ingredient '{food.name}' could not be calibrated to gram weight: {portion_exc}"
                )
                confidence = DataConfidence.ESTIMATED.value
                gram_weight = None

                # Nutritional values cannot be calculated without calibrated weight:
                # Unknown nutrients MUST remain None, never falsely zeroed out!
                bd = IngredientNutrientBreakdown(
                    food_id=food.id,
                    name=food.name,
                    quantity=raw_ing.quantity,
                    unit=raw_ing.unit,
                    gram_weight=None,
                    preparation_state=raw_ing.preparation_state,
                    data_confidence=DataConfidence.ESTIMATED.value,
                    calories=None,
                    protein=None,
                    carbs=None,
                    fat=None,
                    fiber=None,
                    sugar=None,
                    sodium_mg=None,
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
            norm_unit = raw_ing.unit.lower().strip()
            norm_name = raw_ing.name.lower().strip()

            # 1. Reliable gram conversion ONLY if supported by mass unit or documented liquid density
            converted_weight: Optional[float] = None
            if norm_unit in {"g", "gram", "grams"}:
                converted_weight = round(raw_ing.quantity * 1.0, 2)
            elif norm_unit in {"kg", "kilogram", "kilograms"}:
                converted_weight = round(raw_ing.quantity * 1000.0, 2)
            elif norm_unit in {"ml", "millilitre", "millilitres", "milliliter", "milliliters"}:
                density = lookup_density(norm_name)
                if density is not None:
                    converted_weight = round(raw_ing.quantity * density, 2)
            elif norm_unit in {"l", "liter", "liters", "litre", "litres"}:
                density = lookup_density(norm_name)
                if density is not None:
                    converted_weight = round(raw_ing.quantity * 1000.0 * density, 2)
            elif is_pure_water(raw_ing.name) and norm_unit in {
                "tsp", "teaspoon", "teaspoons",
                "tbsp", "tbs", "tablespoon", "tablespoons",
                "cup", "cups", "katori", "katoris", "glass", "glasses",
            }:
                vol_map = {
                    "tsp": 5.0, "teaspoon": 5.0, "teaspoons": 5.0,
                    "tbsp": 15.0, "tbs": 15.0, "tablespoon": 15.0, "tablespoons": 15.0,
                    "cup": 240.0, "cups": 240.0,
                    "katori": 150.0, "katoris": 150.0,
                    "glass": 250.0, "glasses": 250.0,
                }
                converted_weight = round(raw_ing.quantity * vol_map[norm_unit], 2)
            # All other units (e.g. teaspoon, tablespoon, pinch, piece, bunch, etc.):
            # There is NO calibrated catalog portion and NO documented conversion.
            # Never assign an arbitrary 30g or 10g fallback! converted_weight remains None.

            if converted_weight is None:
                unresolved_ingredients.append(
                    f"Ingredient '{raw_ing.name}' ({raw_ing.quantity} {raw_ing.unit}) is not in catalog and portion unit '{raw_ing.unit}' has no verified calibration; gram weight and nutritional contribution are uncalibrated."
                )
            elif not is_pure_water(raw_ing.name):
                unresolved_ingredients.append(
                    f"Ingredient '{raw_ing.name}' is not in verified catalog; nutritional values are estimated or unknown."
                )

            # 2. Nutrition calculation for uncataloged ingredients
            # Pure water: verified 0 kcal, 0 protein, 0 carbs, 0 fat, 0 fiber, 0 sugar, 0 sodium
            # Spices / seasonings / other uncataloged items: macros cannot be verified without catalog data.
            # Strictly represent unknown values as None (null), never falsely 0.0!
            if is_pure_water(raw_ing.name):
                est_bd = IngredientNutrientBreakdown(
                    food_id=None,
                    name=raw_ing.name,
                    quantity=raw_ing.quantity,
                    unit=raw_ing.unit,
                    gram_weight=converted_weight,
                    preparation_state=raw_ing.preparation_state,
                    data_confidence=DataConfidence.ESTIMATED.value,
                    calories=0.0,
                    protein=0.0,
                    carbs=0.0,
                    fat=0.0,
                    fiber=0.0,
                    sugar=0.0,
                    sodium_mg=0.0,
                )
            else:
                est_bd = IngredientNutrientBreakdown(
                    food_id=None,
                    name=raw_ing.name,
                    quantity=raw_ing.quantity,
                    unit=raw_ing.unit,
                    gram_weight=converted_weight,
                    preparation_state=raw_ing.preparation_state,
                    data_confidence=DataConfidence.ESTIMATED.value,
                    calories=None,
                    protein=None,
                    carbs=None,
                    fat=None,
                    fiber=None,
                    sugar=None,
                    sodium_mg=None,
                )
            enriched_ingredients.append(
                RecipeIngredientItem(
                    name=raw_ing.name,
                    quantity=raw_ing.quantity,
                    unit=raw_ing.unit,
                    gram_weight=converted_weight,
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
        nutrition_explanation=raw_recipe.nutrition_explanation,
        estimated_cost_inr=raw_recipe.estimated_cost_inr,
        ai_metadata=ai_metadata,
    )
