from typing import Dict, List, Optional, Tuple, Union

from app.models.food import Food, FoodPortion
from app.schemas.nutrition import (
    DataConfidence,
    IngredientNutrientBreakdown,
    IngredientQuantityInput,
    NutrientCompleteness,
    RecipeNutritionSummary,
)

# Documented density lookup table in g/ml.
# Conversions from millilitres to grams are strictly permitted ONLY when a documented density exists.
# We NEVER assume 1 ml = 1 g for arbitrary ingredients.
DOCUMENTED_DENSITIES: Dict[str, float] = {
    # Dairy & liquids
    "milk": 1.03,
    "whole milk": 1.03,
    "cow milk": 1.03,
    "skimmed milk": 1.035,
    "curd": 1.04,
    "yogurt": 1.04,
    "dahi": 1.04,
    "plain curd": 1.04,
    "whole milk curd": 1.04,
    # Juices & citrus
    "lemon juice": 1.03,
    "lime juice": 1.03,
    # Oils & fats
    "olive oil": 0.92,
    "oil": 0.92,
    "mustard oil": 0.92,
    "vegetable oil": 0.92,
    "sunflower oil": 0.92,
    "ghee": 0.90,
    "butter oil": 0.90,
    "clarified butter": 0.90,
    # Pure water
    "water": 1.00,
}


def lookup_density(ingredient_name: str) -> Optional[float]:
    """Look up verified liquid density (g/ml) for an ingredient."""
    norm_name = ingredient_name.lower().strip()
    if norm_name in DOCUMENTED_DENSITIES:
        return DOCUMENTED_DENSITIES[norm_name]
    for key, density in DOCUMENTED_DENSITIES.items():
        if key in norm_name:
            return density
    return None


# Generic piece/whole synonyms produced by AI or user input
GENERIC_PIECE_UNITS = {
    "piece",
    "pieces",
    "pc",
    "pcs",
    "whole",
    "count",
    "item",
    "items",
}

# Non-whole or divided kitchen portion keywords that must NEVER be matched to a generic 'piece' or 'whole'
NON_WHOLE_UNIT_KEYWORDS = {
    "cup",
    "cups",
    "katori",
    "katoris",
    "glass",
    "glasses",
    "tablespoon",
    "tablespoons",
    "tbsp",
    "teaspoon",
    "teaspoons",
    "tsp",
    "handful",
    "handfuls",
    "bunch",
    "bunches",
    "slice",
    "slices",
    "chopped",
    "grated",
    "minced",
    "shredded",
    "diced",
    "mashed",
    "juice",
    "white",
    "powder",
    "flake",
    "flakes",
    "flour",
    "g",
    "gram",
    "grams",
    "ml",
    "millilitre",
    "millilitres",
    "milliliter",
    "milliliters",
}


def resolve_whole_piece_portion(
    ingredient_name: str,
    portions: Optional[List[FoodPortion]],
) -> Optional[FoodPortion]:
    """
    Safely resolve a generic whole/piece unit ('piece', 'pieces', 'whole')
    to an unambiguous catalog FoodPortion.

    Validation & Safety Invariants:
    1. If portions is empty or None, returns None.
    2. Direct match: If any portion explicitly has a piece/whole unit_name, return it.
    3. Exclude non-whole portion units (cups, tablespoons, grams, slices, chopped, etc.).
    4. Candidate selection:
       - If exactly 1 candidate remains, it is unambiguous.
       - If multiple candidates remain, check for is_default=True. If exactly one default exists, return it.
       - Next, check if exactly one candidate has 'medium' in its unit_name.
       - If all candidates share identical gram_weight, return the first.
       - Otherwise, conflicting/ambiguous portion weights with no default -> return None.
    5. Returns None for ingredients lacking whole-item portions (e.g. flour, oil, milk, lentils).
       Never blindly applies a fruit/vegetable piece portion to unrelated foods.
    """
    if not portions:
        return None

    # 1. Direct match: Check if any portion explicitly has a piece/whole unit_name
    for p in portions:
        p_name = p.unit_name.lower().strip()
        if p_name in GENERIC_PIECE_UNITS:
            return p

    # 2. Filter out non-whole portions (cups, tablespoons, grams, slices, chopped, etc.)
    candidates: List[FoodPortion] = []
    for p in portions:
        p_name = p.unit_name.lower().strip()
        tokens = set(
            p_name.replace("(", " ")
            .replace(")", " ")
            .replace("/", " ")
            .replace("-", " ")
            .replace(",", " ")
            .split()
        )
        if tokens & NON_WHOLE_UNIT_KEYWORDS:
            continue
        candidates.append(p)

    if not candidates:
        return None

    # 3. If exactly one whole candidate exists, it is unambiguous
    if len(candidates) == 1:
        return candidates[0]

    # 4. If multiple candidates exist, check for is_default=True
    default_candidates = [p for p in candidates if getattr(p, "is_default", False)]
    if len(default_candidates) == 1:
        return default_candidates[0]

    # 5. Check if exactly one candidate has 'medium' qualifier
    medium_candidates = [p for p in candidates if "medium" in p.unit_name.lower()]
    if len(medium_candidates) == 1:
        return medium_candidates[0]

    # 6. If all candidates share identical gram_weight, it is non-conflicting
    first_weight = candidates[0].gram_weight
    if all(p.gram_weight == first_weight for p in candidates):
        return candidates[0]

    # Ambiguous portions with conflicting weights and no clear default/medium -> fail safe
    return None


def convert_portion_to_grams(
    ingredient_name: str,
    quantity: float,
    unit: str,
    portions: Optional[List[FoodPortion]] = None,
    preparation_state: str = "raw",
    food_preparation_type: Optional[str] = "raw",
) -> float:
    """
    Convert a measured quantity and unit into gram weight.
    
    Validation & Safety Rules:
    1. Quantity must be strictly positive (> 0).
    2. Grams ('g', 'gram', 'grams') convert directly: quantity * 1.0.
    3. Millilitres ('ml', 'millilitre', 'millilitres', 'milliliter', 'milliliters')
       convert to grams ONLY when a documented density is available. Never assumes 1 ml = 1 g.
    4. Catalog portions are matched against unit_name with safe piece/whole normalization.
    5. Dry/raw weights are strictly distinguished from cooked weights.
    """
    if quantity <= 0:
        raise ValueError(f"Quantity must be strictly positive (> 0). Received: {quantity}")

    norm_unit = unit.lower().strip()
    norm_prep = preparation_state.lower().strip()

    # Distinguish raw from cooked weights:
    # If the underlying food data is raw/dry, do not allow user to pass cooked state without conversion
    if food_preparation_type and "raw" in food_preparation_type.lower() and norm_prep == "cooked":
        raise ValueError(
            f"Cannot apply raw nutrition values of '{ingredient_name}' directly to a cooked weight. "
            "Raw and cooked states have different hydration/yield dynamics."
        )

    # Standard culinary unit aliases (abbreviations, plurals)
    unit_aliases = {
        "kg": "kg",
        "kilogram": "kg",
        "kilograms": "kg",
        "kgs": "kg",
        "g": "g",
        "gm": "g",
        "gms": "g",
        "gram": "g",
        "grams": "g",
        "ml": "ml",
        "millilitre": "ml",
        "millilitres": "ml",
        "milliliter": "ml",
        "milliliters": "ml",
        "l": "l",
        "liter": "l",
        "liters": "l",
        "litre": "l",
        "litres": "l",
        "tbsp": "tablespoon",
        "tbsps": "tablespoon",
        "tbs": "tablespoon",
        "tablespoon": "tablespoon",
        "tablespoons": "tablespoon",
        "tsp": "teaspoon",
        "tsps": "teaspoon",
        "teaspoon": "teaspoon",
        "teaspoons": "teaspoon",
        "cups": "cup",
        "katoris": "katori",
        "cloves": "clove",
        "bunches": "bunch",
        "slices": "slice",
        "glasses": "glass",
        "plates": "plate",
        "rotis": "roti",
        "parathas": "paratha",
        "chillas": "chilla",
        "dosas": "dosa",
        "idlis": "idli",
        "bowls": "bowl",
        "fillets": "fillet",
        "servings": "serving",
        "handfuls": "handful",
    }
    norm_unit = unit_aliases.get(norm_unit, norm_unit)

    # 1. Direct mass measurements (g, kg)
    if norm_unit == "g":
        return round(quantity * 1.0, 3)
    if norm_unit == "kg":
        return round(quantity * 1000.0, 3)

    # 2. Fluid volume measurements with documented density check (ml, l)
    if norm_unit in {"ml", "l"}:
        density = lookup_density(ingredient_name)
        if density is None:
            raise ValueError(
                f"Cannot convert '{quantity} {unit}' for '{ingredient_name}' to grams: "
                "no documented density available. Millilitres cannot be assumed to equal grams without verified density."
            )
        vol_ml = quantity * 1000.0 if norm_unit == "l" else quantity
        return round(vol_ml * density, 3)

    # 3. Catalog portion matching
    if portions:
        # 3a. Direct exact unit name match
        for p in portions:
            p_unit_norm = unit_aliases.get(p.unit_name.lower().strip(), p.unit_name.lower().strip())
            if norm_unit == p_unit_norm or norm_unit == p.unit_name.lower().strip():
                return round(quantity * p.gram_weight, 3)

        # 3b. Generic whole/piece unit normalization
        if norm_unit in GENERIC_PIECE_UNITS:
            whole_portion = resolve_whole_piece_portion(ingredient_name, portions)
            if whole_portion is not None:
                return round(quantity * whole_portion.gram_weight, 3)

        # 3c. Substring or token matching for qualified units (e.g. 'cup' matching 'cup fresh', 'tablespoon' matching 'tablespoon chopped')
        for p in portions:
            p_unit = p.unit_name.lower().strip()
            if norm_unit not in GENERIC_PIECE_UNITS and (norm_unit in p_unit or p_unit in norm_unit):
                return round(quantity * p.gram_weight, 3)

    # 4. Documented liquid volume spoon/cup/katori conversions ONLY when density is verified
    # (Never assumes arbitrary density for solids or unverified liquids)
    liquid_volume_ml = {
        "teaspoon": 5.0,
        "tablespoon": 15.0,
        "cup": 240.0,
        "katori": 150.0,
        "glass": 250.0,
    }
    if norm_unit in liquid_volume_ml:
        density = lookup_density(ingredient_name)
        if density is not None:
            return round(quantity * liquid_volume_ml[norm_unit] * density, 3)

    # If portion matching failed
    raise ValueError(
        f"Unknown or uncalibrated portion unit '{unit}' for '{ingredient_name}'. "
        "Available catalog units: " + (", ".join([p.unit_name for p in portions]) if portions else "None")
    )


def calculate_ingredient_nutrition(
    food: Food,
    quantity: float,
    unit: str,
    preparation_state: str = "raw",
) -> IngredientNutrientBreakdown:
    """
    Calculate nutritional breakdown for an ingredient portion based on verified per-100g catalog values.
    
    Guarantees:
    - Macros (calories, protein, carbs, fat) are scaled linearly: value_100g * (gram_weight / 100.0).
    - Unknown optional nutrients (fiber, sugar, sodium) remain NULL (None). Never treated as zero.
    - Data confidence reflects source confidence.
    """
    gram_weight = convert_portion_to_grams(
        ingredient_name=food.name,
        quantity=quantity,
        unit=unit,
        portions=food.portions,
        preparation_state=preparation_state,
        food_preparation_type=food.preparation_type,
    )

    factor = gram_weight / 100.0

    calories = round(food.calories_per_100g * factor, 2)
    protein = round(food.protein_per_100g * factor, 2)
    carbs = round(food.carbs_per_100g * factor, 2)
    fat = round(food.fat_per_100g * factor, 2)

    # Strict NULL preservation for optional micronutrients
    fiber = round(food.fiber_per_100g * factor, 2) if food.fiber_per_100g is not None else None
    sugar = round(food.sugar_per_100g * factor, 2) if food.sugar_per_100g is not None else None
    sodium_mg = round(food.sodium_mg_per_100g * factor, 2) if food.sodium_mg_per_100g is not None else None

    return IngredientNutrientBreakdown(
        food_id=food.id,
        name=food.name,
        quantity=quantity,
        unit=unit,
        gram_weight=gram_weight,
        preparation_state=preparation_state,
        data_confidence=food.data_confidence or DataConfidence.VERIFIED.value,
        calories=calories,
        protein=protein,
        carbs=carbs,
        fat=fat,
        fiber=fiber,
        sugar=sugar,
        sodium_mg=sodium_mg,
    )


def calculate_recipe_nutrition(
    ingredients: List[IngredientNutrientBreakdown],
    servings: int = 1,
) -> RecipeNutritionSummary:
    """
    Aggregate nutrition for a composite recipe or meal across multiple ingredients.
    
    Guarantees:
    1. Zero double-counting: Each breakdown entry is counted exactly once.
    2. Strict NULL propagation: If ANY ingredient has None for an optional nutrient (fiber, sugar, sodium),
       the recipe's total for that nutrient evaluates to None.
    3. NutrientCompleteness tracking: Provides transparent reporting of known subtotal, completeness status,
       and list of ingredients missing that nutrient.
    4. Per-serving splits: Accurately computed by dividing totals by servings (servings >= 1).
    5. Data confidence: "calculated" if all ingredients are verified; "estimated" if any ingredient is estimated.
    """
    if servings < 1:
        raise ValueError(f"Servings must be at least 1. Received: {servings}")

    if not ingredients:
        empty_completeness = NutrientCompleteness(
            known_subtotal=0.0,
            is_complete=True,
            missing_count=0,
            missing_ingredient_names=[],
        )
        return RecipeNutritionSummary(
            servings=servings,
            total_weight_g=0.0,
            data_confidence=DataConfidence.CALCULATED.value,
            calories=0.0,
            protein=0.0,
            carbs=0.0,
            fat=0.0,
            fiber=0.0,
            sugar=0.0,
            sodium_mg=0.0,
            calories_completeness=empty_completeness,
            protein_completeness=empty_completeness,
            carbs_completeness=empty_completeness,
            fat_completeness=empty_completeness,
            fiber_completeness=empty_completeness,
            sugar_completeness=empty_completeness,
            sodium_completeness=empty_completeness,
            per_serving_calories=0.0,
            per_serving_protein=0.0,
            per_serving_carbs=0.0,
            per_serving_fat=0.0,
            per_serving_fiber=0.0,
            per_serving_sugar=0.0,
            per_serving_sodium_mg=0.0,
            ingredients=[],
            notes=["No ingredients provided."],
        )

    total_weight_g = round(sum(ing.gram_weight for ing in ingredients if ing.gram_weight is not None), 2)

    # Macro aggregation with strict completeness tracking and NULL preservation
    # Calories
    known_calories = [ing.calories for ing in ingredients if ing.calories is not None]
    missing_calories = [ing.name for ing in ingredients if ing.calories is None]
    calories_is_complete = (len(missing_calories) == 0)
    cal_sub = round(sum(known_calories), 2)
    calories_completeness = NutrientCompleteness(
        known_subtotal=cal_sub,
        is_complete=calories_is_complete,
        missing_count=len(missing_calories),
        missing_ingredient_names=missing_calories,
        per_serving_known_subtotal=round(cal_sub / servings, 2),
    )
    total_calories = cal_sub if calories_is_complete else None

    # Protein
    known_protein = [ing.protein for ing in ingredients if ing.protein is not None]
    missing_protein = [ing.name for ing in ingredients if ing.protein is None]
    protein_is_complete = (len(missing_protein) == 0)
    pro_sub = round(sum(known_protein), 2)
    protein_completeness = NutrientCompleteness(
        known_subtotal=pro_sub,
        is_complete=protein_is_complete,
        missing_count=len(missing_protein),
        missing_ingredient_names=missing_protein,
        per_serving_known_subtotal=round(pro_sub / servings, 2),
    )
    total_protein = pro_sub if protein_is_complete else None

    # Carbs
    known_carbs = [ing.carbs for ing in ingredients if ing.carbs is not None]
    missing_carbs = [ing.name for ing in ingredients if ing.carbs is None]
    carbs_is_complete = (len(missing_carbs) == 0)
    carb_sub = round(sum(known_carbs), 2)
    carbs_completeness = NutrientCompleteness(
        known_subtotal=carb_sub,
        is_complete=carbs_is_complete,
        missing_count=len(missing_carbs),
        missing_ingredient_names=missing_carbs,
        per_serving_known_subtotal=round(carb_sub / servings, 2),
    )
    total_carbs = carb_sub if carbs_is_complete else None

    # Fat
    known_fat = [ing.fat for ing in ingredients if ing.fat is not None]
    missing_fat = [ing.name for ing in ingredients if ing.fat is None]
    fat_is_complete = (len(missing_fat) == 0)
    fat_sub = round(sum(known_fat), 2)
    fat_completeness = NutrientCompleteness(
        known_subtotal=fat_sub,
        is_complete=fat_is_complete,
        missing_count=len(missing_fat),
        missing_ingredient_names=missing_fat,
        per_serving_known_subtotal=round(fat_sub / servings, 2),
    )
    total_fat = fat_sub if fat_is_complete else None

    # Optional micronutrients aggregation with strict NULL preservation
    # Fiber
    known_fiber = [ing.fiber for ing in ingredients if ing.fiber is not None]
    missing_fiber = [ing.name for ing in ingredients if ing.fiber is None]
    fiber_is_complete = (len(missing_fiber) == 0)
    fiber_completeness = NutrientCompleteness(
        known_subtotal=round(sum(known_fiber), 2),
        is_complete=fiber_is_complete,
        missing_count=len(missing_fiber),
        missing_ingredient_names=missing_fiber,
    )
    total_fiber = fiber_completeness.known_subtotal if fiber_is_complete else None

    # Sugar
    known_sugar = [ing.sugar for ing in ingredients if ing.sugar is not None]
    missing_sugar = [ing.name for ing in ingredients if ing.sugar is None]
    sugar_is_complete = (len(missing_sugar) == 0)
    sugar_completeness = NutrientCompleteness(
        known_subtotal=round(sum(known_sugar), 2),
        is_complete=sugar_is_complete,
        missing_count=len(missing_sugar),
        missing_ingredient_names=missing_sugar,
    )
    total_sugar = sugar_completeness.known_subtotal if sugar_is_complete else None

    # Sodium
    known_sodium = [ing.sodium_mg for ing in ingredients if ing.sodium_mg is not None]
    missing_sodium = [ing.name for ing in ingredients if ing.sodium_mg is None]
    sodium_is_complete = (len(missing_sodium) == 0)
    sodium_completeness = NutrientCompleteness(
        known_subtotal=round(sum(known_sodium), 2),
        is_complete=sodium_is_complete,
        missing_count=len(missing_sodium),
        missing_ingredient_names=missing_sodium,
    )
    total_sodium_mg = sodium_completeness.known_subtotal if sodium_is_complete else None

    # Data confidence classification: strictly requires all ingredients to have verified data, calibrated gram weight, and complete macros
    is_all_verified = (
        all(
            ing.data_confidence == DataConfidence.VERIFIED.value and ing.gram_weight is not None
            for ing in ingredients
        )
        and calories_is_complete
        and protein_is_complete
        and carbs_is_complete
        and fat_is_complete
    )
    recipe_confidence = (
        DataConfidence.CALCULATED.value if is_all_verified else DataConfidence.ESTIMATED.value
    )

    # Per serving division (None if total is None)
    per_serving_calories = round(total_calories / servings, 2) if total_calories is not None else None
    per_serving_protein = round(total_protein / servings, 2) if total_protein is not None else None
    per_serving_carbs = round(total_carbs / servings, 2) if total_carbs is not None else None
    per_serving_fat = round(total_fat / servings, 2) if total_fat is not None else None
    per_serving_fiber = round(total_fiber / servings, 2) if total_fiber is not None else None
    per_serving_sugar = round(total_sugar / servings, 2) if total_sugar is not None else None
    per_serving_sodium_mg = round(total_sodium_mg / servings, 2) if total_sodium_mg is not None else None

    verified_count = sum(1 for ing in ingredients if ing.calories is not None and ing.food_id is not None)
    unresolved_count = sum(1 for ing in ingredients if ing.calories is None or ing.gram_weight is None)
    has_known_calories = len(known_calories) > 0
    has_known_protein = len(known_protein) > 0
    has_known_carbs = len(known_carbs) > 0
    has_known_fat = len(known_fat) > 0
    is_partial = (not calories_is_complete) and has_known_calories

    partial_calories = cal_sub if has_known_calories else None
    partial_protein = pro_sub if has_known_protein else None
    partial_carbs = carb_sub if has_known_carbs else None
    partial_fat = fat_sub if has_known_fat else None

    partial_per_serving_calories = round(partial_calories / servings, 2) if partial_calories is not None else None
    partial_per_serving_protein = round(partial_protein / servings, 2) if partial_protein is not None else None
    partial_per_serving_carbs = round(partial_carbs / servings, 2) if partial_carbs is not None else None
    partial_per_serving_fat = round(partial_fat / servings, 2) if partial_fat is not None else None

    notes: List[str] = []
    uncalibrated = [ing.name for ing in ingredients if ing.gram_weight is None]
    if uncalibrated:
        notes.append(f"Total recipe weight excludes uncalibrated ingredients: {', '.join(uncalibrated)}.")
    if not calories_is_complete:
        notes.append(f"Calories are incomplete: missing values for {', '.join(missing_calories)}.")
    if not protein_is_complete:
        notes.append(f"Protein is incomplete: missing values for {', '.join(missing_protein)}.")
    if not carbs_is_complete:
        notes.append(f"Carbs are incomplete: missing values for {', '.join(missing_carbs)}.")
    if not fat_is_complete:
        notes.append(f"Fat is incomplete: missing values for {', '.join(missing_fat)}.")
    if not fiber_is_complete:
        notes.append(f"Fiber is incomplete: missing values for {', '.join(missing_fiber)}.")
    if not sugar_is_complete:
        notes.append(f"Sugar is incomplete: missing values for {', '.join(missing_sugar)}.")
    if not sodium_is_complete:
        notes.append(f"Sodium is incomplete: missing values for {', '.join(missing_sodium)}.")

    return RecipeNutritionSummary(
        servings=servings,
        total_weight_g=total_weight_g,
        data_confidence=recipe_confidence,
        calories=total_calories,
        protein=total_protein,
        carbs=total_carbs,
        fat=total_fat,
        fiber=total_fiber,
        sugar=total_sugar,
        sodium_mg=total_sodium_mg,
        calories_completeness=calories_completeness,
        protein_completeness=protein_completeness,
        carbs_completeness=carbs_completeness,
        fat_completeness=fat_completeness,
        fiber_completeness=fiber_completeness,
        sugar_completeness=sugar_completeness,
        sodium_completeness=sodium_completeness,
        per_serving_calories=per_serving_calories,
        per_serving_protein=per_serving_protein,
        per_serving_carbs=per_serving_carbs,
        per_serving_fat=per_serving_fat,
        per_serving_fiber=per_serving_fiber,
        per_serving_sugar=per_serving_sugar,
        per_serving_sodium_mg=per_serving_sodium_mg,
        is_partial=is_partial,
        verified_ingredient_count=verified_count,
        unresolved_ingredient_count=unresolved_count,
        partial_calories=partial_calories,
        partial_protein=partial_protein,
        partial_carbs=partial_carbs,
        partial_fat=partial_fat,
        partial_per_serving_calories=partial_per_serving_calories,
        partial_per_serving_protein=partial_per_serving_protein,
        partial_per_serving_carbs=partial_per_serving_carbs,
        partial_per_serving_fat=partial_per_serving_fat,
        ingredients=ingredients,
        notes=notes,
    )
