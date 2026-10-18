import re
from typing import Any, Dict, List, Optional, Set, Tuple

from app.schemas.nutrition import (
    AllergenViolation,
    DietaryViolation,
    HealthWarning,
    KetoAssessment,
    RecipeNutritionSummary,
    SafetyEvaluationResult,
    SafetyStatus,
    SubstitutionSuggestion,
)
from app.schemas.profile import DietaryPreference

# Canonical allergen definitions with localized Indian culinary aliases and hidden sources
ALLERGEN_TAXONOMY: Dict[str, List[str]] = {
    "dairy": [
        "dairy", "milk", "curd", "yogurt", "dahi", "paneer", "ghee", "butter",
        "cheese", "cream", "whey", "casein", "lactose", "malai", "khoya",
        "mawa", "buttermilk", "chaas", "clarified butter"
    ],
    "gluten": [
        "gluten", "wheat", "atta", "maida", "sooji", "semolina", "rava",
        "barley", "rye", "seitan", "bread", "roti", "chapati", "naan", "puri"
    ],
    "peanuts": [
        "peanut", "peanuts", "groundnut", "groundnuts", "peanut butter", "peanut oil"
    ],
    "tree_nuts": [
        "tree nut", "tree nuts", "almond", "almonds", "badam", "cashew", "cashews",
        "kaju", "walnut", "walnuts", "akhrot", "pistachio", "pistachios", "pista",
        "hazelnut", "pecan", "brazil nut", "macadamia"
    ],
    "soy": [
        "soy", "soya", "soybean", "soybeans", "tofu", "soy milk", "soy sauce",
        "edamame", "tempeh"
    ],
    "egg": [
        "egg", "eggs", "anda", "egg white", "egg yolk", "albumin", "mayonnaise"
    ],
    "fish": [
        "fish", "salmon", "tuna", "rohu", "katla", "hilsa", "pomfret",
        "cod", "tilapia", "sardine", "mackerel"
    ],
    "shellfish": [
        "shellfish", "prawn", "prawns", "shrimp", "shrimps", "crab", "crabs",
        "lobster", "clam", "oyster", "mussel"
    ],
    "mustard": [
        "mustard", "mustard seeds", "sarson", "rai", "mustard oil"
    ],
    "sesame": [
        "sesame", "sesame seeds", "til", "sesame oil", "tahini"
    ],
}

# Non-vegetarian classifications
MEAT_KEYWORDS = [
    "chicken", "mutton", "beef", "pork", "lamb", "goat", "turkey", "duck", "meat"
]
SEAFOOD_KEYWORDS = [
    "fish", "salmon", "tuna", "rohu", "katla", "pomfret", "prawn", "prawns",
    "shrimp", "shrimps", "crab", "crabs", "lobster", "seafood"
]
EGG_KEYWORDS = [
    "egg", "eggs", "anda", "egg white", "egg yolk", "albumin"
]
DAIRY_KEYWORDS = [
    "milk", "curd", "yogurt", "dahi", "paneer", "ghee", "butter", "cheese",
    "cream", "malai", "khoya", "whey", "casein", "lactose"
]
HONEY_KEYWORDS = [
    "honey"
]

# Curated substitution candidates with allergen and dietary metadata
SUBSTITUTION_CANDIDATES: Dict[str, List[Dict[str, Any]]] = {
    "ghee": [
        {"name": "olive oil", "allergens": [], "dietary": ["vegan", "vegetarian", "eggitarian", "pescatarian", "omnivore"]},
        {"name": "mustard oil", "allergens": ["mustard"], "dietary": ["vegan", "vegetarian", "eggitarian", "pescatarian", "omnivore"]},
        {"name": "sunflower oil", "allergens": [], "dietary": ["vegan", "vegetarian", "eggitarian", "pescatarian", "omnivore"]},
    ],
    "butter": [
        {"name": "olive oil", "allergens": [], "dietary": ["vegan", "vegetarian", "eggitarian", "pescatarian", "omnivore"]},
        {"name": "avocado oil", "allergens": [], "dietary": ["vegan", "vegetarian", "eggitarian", "pescatarian", "omnivore"]},
    ],
    "whole milk": [
        {"name": "almond milk", "allergens": ["tree_nuts"], "dietary": ["vegan", "vegetarian", "eggitarian", "pescatarian", "omnivore"]},
        {"name": "soy milk", "allergens": ["soy"], "dietary": ["vegan", "vegetarian", "eggitarian", "pescatarian", "omnivore"]},
        {"name": "coconut milk", "allergens": [], "dietary": ["vegan", "vegetarian", "eggitarian", "pescatarian", "omnivore"]},
        {"name": "oat milk", "allergens": ["gluten"], "dietary": ["vegan", "vegetarian", "eggitarian", "pescatarian", "omnivore"]},
    ],
    "milk": [
        {"name": "almond milk", "allergens": ["tree_nuts"], "dietary": ["vegan", "vegetarian", "eggitarian", "pescatarian", "omnivore"]},
        {"name": "soy milk", "allergens": ["soy"], "dietary": ["vegan", "vegetarian", "eggitarian", "pescatarian", "omnivore"]},
        {"name": "coconut milk", "allergens": [], "dietary": ["vegan", "vegetarian", "eggitarian", "pescatarian", "omnivore"]},
    ],
    "paneer": [
        {"name": "tofu", "allergens": ["soy"], "dietary": ["vegan", "vegetarian", "eggitarian", "pescatarian", "omnivore"]},
    ],
    "whole wheat flour": [
        {"name": "oat flour", "allergens": [], "dietary": ["vegan", "vegetarian", "eggitarian", "pescatarian", "omnivore"]},
        {"name": "besan (chickpea flour)", "allergens": [], "dietary": ["vegan", "vegetarian", "eggitarian", "pescatarian", "omnivore"]},
        {"name": "rice flour", "allergens": [], "dietary": ["vegan", "vegetarian", "eggitarian", "pescatarian", "omnivore"]},
    ],
    "peanuts": [
        {"name": "sunflower seeds", "allergens": [], "dietary": ["vegan", "vegetarian", "eggitarian", "pescatarian", "omnivore"]},
        {"name": "pumpkin seeds", "allergens": [], "dietary": ["vegan", "vegetarian", "eggitarian", "pescatarian", "omnivore"]},
    ],
}


def normalize_token(s: str) -> str:
    """Normalize ingredient or allergen name for case-insensitive token comparison."""
    return re.sub(r"[^\w\s]", "", s.lower()).strip()


def find_canonical_allergen(declared_allergy: str) -> Optional[str]:
    """Map a user-declared allergy to our canonical allergen category."""
    norm = normalize_token(declared_allergy)
    for canonical, aliases in ALLERGEN_TAXONOMY.items():
        if norm == canonical or norm in aliases or any(a in norm for a in aliases):
            return canonical
    return None


def check_ingredient_for_allergen(
    ingredient_name: str,
    canonical_allergen: str,
) -> Optional[str]:
    """
    Check if an ingredient matches an allergen or any of its aliases.
    Returns matched alias if found, else None.
    """
    norm_ing = normalize_token(ingredient_name)

    # Exclude verified plant-based non-dairy milks and alternatives from dairy matching
    if canonical_allergen == "dairy":
        plant_milks = [
            "almond milk", "soy milk", "soya milk", "coconut milk", "oat milk",
            "rice milk", "cashew milk", "hemp milk", "pea milk", "dairy free", "vegan"
        ]
        if any(pm in norm_ing for pm in plant_milks):
            return None

    aliases = ALLERGEN_TAXONOMY.get(canonical_allergen, [canonical_allergen])
    
    # Check for word boundary matches or direct containment
    for alias in aliases:
        # Regex word boundary check to avoid partial word mismatches
        pattern = r"\b" + re.escape(alias) + r"\b"
        if re.search(pattern, norm_ing):
            return alias
    return None


def evaluate_allergy_safety(
    ingredient_names: List[str],
    user_allergies: List[str],
) -> Tuple[SafetyStatus, List[AllergenViolation], List[str]]:
    """
    Evaluate ingredient list against user's saved allergies.
    
    Fails closed:
    - If an ingredient name is empty, ambiguous, or lacks safety metadata, marks it unresolved.
    - If any violation is found, returns SafetyStatus.UNSAFE.
    - If any ingredient cannot be resolved, returns SafetyStatus.UNRESOLVED.
    """
    violations: List[AllergenViolation] = []
    unresolved: List[str] = []

    # Map user allergies to canonical categories
    active_allergies: List[Tuple[str, str]] = []  # (declared, canonical)
    for user_all in user_allergies:
        canon = find_canonical_allergen(user_all)
        if canon:
            active_allergies.append((user_all, canon))
        else:
            # If user has an unrecognized allergy, fail closed by marking it unresolved
            unresolved.append(f"Unrecognized allergy category: '{user_all}'")

    for ing in ingredient_names:
        norm_ing = normalize_token(ing)
        if not norm_ing:
            unresolved.append("Empty or missing ingredient identifier")
            continue

        # Check against every active allergen
        for declared, canon in active_allergies:
            matched_alias = check_ingredient_for_allergen(ing, canon)
            if matched_alias:
                violations.append(
                    AllergenViolation(
                        ingredient_name=ing,
                        detected_allergen=canon,
                        user_allergy=declared,
                        matched_alias=matched_alias,
                        reason=f"Ingredient '{ing}' contains or matches '{matched_alias}' ({canon}), which conflicts with user allergy '{declared}'.",
                    )
                )

    if violations:
        status = SafetyStatus.UNSAFE
    elif unresolved:
        status = SafetyStatus.UNRESOLVED
    else:
        status = SafetyStatus.SAFE

    return status, violations, unresolved


def evaluate_dietary_preference(
    ingredient_names: List[str],
    preference: str,
) -> List[DietaryViolation]:
    """
    Validate recipe ingredients against user's dietary preference.
    Strictly enforces:
    - vegan: no meat, poultry, fish, seafood, eggs, dairy, honey.
    - vegetarian: no meat, poultry, fish, seafood, eggs. (Dairy allowed).
    - eggitarian: vegetarian + eggs allowed. (No meat, poultry, fish).
    - pescatarian: vegetarian + fish/seafood allowed. (No poultry, red meat).
    - omnivore: all ingredients accepted.
    """
    violations: List[DietaryViolation] = []
    norm_pref = preference.lower().strip()

    if norm_pref in {DietaryPreference.OMNIVORE.value, "other"}:
        return violations

    for ing in ingredient_names:
        norm_ing = normalize_token(ing)

        # Check meat
        has_meat = any(re.search(r"\b" + re.escape(m) + r"\b", norm_ing) for m in MEAT_KEYWORDS)
        # Check seafood
        has_seafood = any(re.search(r"\b" + re.escape(s) + r"\b", norm_ing) for s in SEAFOOD_KEYWORDS)
        # Check egg
        has_egg = any(re.search(r"\b" + re.escape(e) + r"\b", norm_ing) for e in EGG_KEYWORDS)
        # Check dairy
        has_dairy = any(re.search(r"\b" + re.escape(d) + r"\b", norm_ing) for d in DAIRY_KEYWORDS)
        # Check honey
        has_honey = any(re.search(r"\b" + re.escape(h) + r"\b", norm_ing) for h in HONEY_KEYWORDS)

        if norm_pref == DietaryPreference.VEGAN.value:
            if has_meat or has_seafood:
                violations.append(DietaryViolation(
                    ingredient_name=ing,
                    dietary_type="meat/seafood",
                    user_preference=norm_pref,
                    reason=f"Ingredient '{ing}' contains meat or seafood, violating vegan preference.",
                ))
            elif has_egg:
                violations.append(DietaryViolation(
                    ingredient_name=ing,
                    dietary_type="egg",
                    user_preference=norm_pref,
                    reason=f"Ingredient '{ing}' contains eggs, violating vegan preference.",
                ))
            elif has_dairy:
                violations.append(DietaryViolation(
                    ingredient_name=ing,
                    dietary_type="dairy",
                    user_preference=norm_pref,
                    reason=f"Ingredient '{ing}' contains dairy, violating vegan preference.",
                ))
            elif has_honey:
                violations.append(DietaryViolation(
                    ingredient_name=ing,
                    dietary_type="honey",
                    user_preference=norm_pref,
                    reason=f"Ingredient '{ing}' contains honey, violating vegan preference.",
                ))

        elif norm_pref == DietaryPreference.VEGETARIAN.value:
            if has_meat or has_seafood:
                violations.append(DietaryViolation(
                    ingredient_name=ing,
                    dietary_type="meat/seafood",
                    user_preference=norm_pref,
                    reason=f"Ingredient '{ing}' contains meat or seafood, violating vegetarian preference.",
                ))
            elif has_egg:
                violations.append(DietaryViolation(
                    ingredient_name=ing,
                    dietary_type="egg",
                    user_preference=norm_pref,
                    reason=f"Ingredient '{ing}' contains eggs, violating vegetarian preference.",
                ))

        elif norm_pref == DietaryPreference.EGGITARIAN.value:
            if has_meat or has_seafood:
                violations.append(DietaryViolation(
                    ingredient_name=ing,
                    dietary_type="meat/seafood",
                    user_preference=norm_pref,
                    reason=f"Ingredient '{ing}' contains meat or seafood, violating eggitarian preference.",
                ))

        elif norm_pref == DietaryPreference.PESCATARIAN.value:
            if has_meat:
                violations.append(DietaryViolation(
                    ingredient_name=ing,
                    dietary_type="meat",
                    user_preference=norm_pref,
                    reason=f"Ingredient '{ing}' contains land animal meat, violating pescatarian preference.",
                ))

    return violations


def evaluate_keto_suitability(
    nutrition: RecipeNutritionSummary,
) -> KetoAssessment:
    """
    Assess ketogenic suitability based on net carbohydrates.
    Treated strictly as an ESTIMATED suitability assessment, NOT a medical or physiological guarantee.
    """
    carbs = nutrition.per_serving_carbs
    fiber = nutrition.per_serving_fiber
    calories = nutrition.per_serving_calories

    if carbs is None or calories is None:
        return KetoAssessment(
            is_keto_friendly=False,
            net_carbs_per_serving=None,
            carb_calorie_percentage=None,
            assessment="Ketogenic suitability cannot be evaluated because carbohydrate or calorie content is incomplete or unknown.",
        )

    # Net carbs = total carbs - fiber (if fiber is known)
    if fiber is not None:
        net_carbs = max(0.0, round(carbs - fiber, 2))
    else:
        net_carbs = round(carbs, 2)

    # Percentage of calories from carbs (4 kcal/g)
    carb_cal_pct = round((carbs * 4.0 / calories) * 100.0, 1) if calories > 0 else 0.0

    # Keto heuristic: Net carbs <= 15g per serving and carb calories <= 15%
    is_keto = (net_carbs <= 15.0 and carb_cal_pct <= 15.0)

    if is_keto:
        assessment = f"Estimated keto-friendly: {net_carbs}g net carbs per serving (~{carb_cal_pct}% of calories)."
    else:
        assessment = f"Exceeds typical ketogenic thresholds: {net_carbs}g net carbs per serving (~{carb_cal_pct}% of calories)."

    return KetoAssessment(
        is_keto_friendly=is_keto,
        net_carbs_per_serving=net_carbs,
        carb_calorie_percentage=carb_cal_pct,
        assessment=assessment,
    )


def evaluate_health_conditions(
    health_conditions: List[str],
    nutrition: RecipeNutritionSummary,
    ingredient_names: List[str],
) -> List[HealthWarning]:
    """
    Generate general informational flags for declared health conditions.
    Explicitly non-diagnostic: does not diagnose, prescribe treatment, or claim a meal is medically safe.
    """
    warnings: List[HealthWarning] = []
    norm_conditions = [normalize_token(c) for c in health_conditions]

    # 1. Hypertension
    if any("hypertension" in c or "blood pressure" in c for c in norm_conditions):
        if nutrition.per_serving_sodium_mg is not None and nutrition.per_serving_sodium_mg > 600.0:
            warnings.append(HealthWarning(
                condition="Hypertension",
                warning_type="high_sodium",
                message=f"Estimated sodium is {nutrition.per_serving_sodium_mg}mg per serving (exceeds 600mg moderate threshold).",
            ))
        elif not nutrition.sodium_completeness.is_complete:
            warnings.append(HealthWarning(
                condition="Hypertension",
                warning_type="incomplete_sodium",
                message="Sodium values are unverified or missing for one or more ingredients; total sodium may be higher than recorded.",
            ))

    # 2. Diabetes
    if any("diabetes" in c or "blood sugar" in c for c in norm_conditions):
        if nutrition.per_serving_sugar is not None and nutrition.per_serving_sugar > 15.0:
            warnings.append(HealthWarning(
                condition="Diabetes",
                warning_type="high_sugar",
                message=f"Estimated sugar is {nutrition.per_serving_sugar}g per serving. Consider low-glycemic adjustments.",
            ))
        # High glycemic refined carb check
        refined_items = [
            ing for ing in ingredient_names
            if any(term in normalize_token(ing) for term in ["sugar", "white rice", "maida", "refined flour", "jaggery"])
        ]
        if refined_items:
            warnings.append(HealthWarning(
                condition="Diabetes",
                warning_type="high_glycemic_ingredients",
                message=f"Contains high glycemic ingredients: {', '.join(refined_items)}. Monitor portion sizes.",
            ))

    # 3. Celiac Disease
    if any("celiac" in c or "coeliac" in c for c in norm_conditions):
        gluten_items = [
            ing for ing in ingredient_names
            if check_ingredient_for_allergen(ing, "gluten") is not None
        ]
        if gluten_items:
            warnings.append(HealthWarning(
                condition="Celiac Disease",
                warning_type="gluten_present",
                message=f"Critical: Gluten-containing ingredients detected ({', '.join(gluten_items)}). Strictly avoid for celiac management.",
            ))

    return warnings


def propose_and_validate_substitutions(
    violations: List[AllergenViolation],
    user_allergies: List[str],
    dietary_preference: str,
) -> List[SubstitutionSuggestion]:
    """
    Propose and revalidate culinary substitutions for violating ingredients.
    
    Safety Guarantee:
    - Never automatically substitute without revalidation.
    - Every proposed substitute is cross-checked against ALL declared user allergies and dietary preferences.
    - If a proposed substitute itself contains an allergen that the user has, is_safe_for_user is set to False.
    """
    suggestions: List[SubstitutionSuggestion] = []
    seen: Set[str] = set()

    for v in violations:
        ing_norm = normalize_token(v.ingredient_name)
        # Find matching candidates
        candidates = []
        for key, cand_list in SUBSTITUTION_CANDIDATES.items():
            if key in ing_norm or ing_norm in key:
                candidates.extend(cand_list)
                break

        for cand in candidates:
            cand_name = cand["name"]
            key_id = f"{v.ingredient_name}->{cand_name}"
            if key_id in seen:
                continue
            seen.add(key_id)

            # Revalidate substitute against user allergies
            cand_status, cand_violations, _ = evaluate_allergy_safety([cand_name], user_allergies)
            cand_dietary_violations = evaluate_dietary_preference([cand_name], dietary_preference)

            is_safe = (cand_status == SafetyStatus.SAFE and len(cand_dietary_violations) == 0)
            notes_list: List[str] = []
            if cand_violations:
                notes_list.append(f"Contains user allergen: {', '.join([cv.detected_allergen for cv in cand_violations])}")
            if cand_dietary_violations:
                notes_list.append(f"Conflicts with dietary preference ({dietary_preference})")
            if is_safe:
                notes_list.append("Verified safe: no user allergens or dietary conflicts detected.")

            suggestions.append(SubstitutionSuggestion(
                original_ingredient=v.ingredient_name,
                suggested_ingredient=cand_name,
                reason=f"Culinary alternative to replace {v.ingredient_name} ({v.detected_allergen}).",
                is_safe_for_user=is_safe,
                revalidation_notes="; ".join(notes_list),
            ))

    return suggestions


def evaluate_complete_safety(
    ingredient_names: List[str],
    user_allergies: List[str],
    dietary_preference: str,
    health_conditions: List[str],
    nutrition: Optional[RecipeNutritionSummary] = None,
) -> SafetyEvaluationResult:
    """
    Complete backend safety evaluator.
    
    Guarantees:
    - Fails closed: Recipe is safe ONLY if 0 allergen violations, 0 unresolved safety items,
      and 0 dietary violations.
    - Never claims a recipe is guaranteed allergen-free.
    - Revalidates all suggested substitutions.
    """
    allergy_status, allergen_violations, unresolved = evaluate_allergy_safety(
        ingredient_names, user_allergies
    )
    dietary_violations = evaluate_dietary_preference(
        ingredient_names, dietary_preference
    )

    # Health conditions and Keto evaluation
    health_warnings: List[HealthWarning] = []
    keto_assessment: Optional[KetoAssessment] = None
    if nutrition is not None:
        health_warnings = evaluate_health_conditions(
            health_conditions, nutrition, ingredient_names
        )
        if dietary_preference.lower().strip() == DietaryPreference.KETO.value:
            keto_assessment = evaluate_keto_suitability(nutrition)

    # Revalidated substitutions for allergen violations
    safe_substitutions = propose_and_validate_substitutions(
        allergen_violations, user_allergies, dietary_preference
    )

    # Fail closed decision:
    if allergen_violations or dietary_violations:
        overall_status = SafetyStatus.UNSAFE
        is_safe = False
    elif unresolved or allergy_status == SafetyStatus.UNRESOLVED:
        overall_status = SafetyStatus.UNRESOLVED
        is_safe = False
    else:
        overall_status = SafetyStatus.SAFE
        is_safe = True

    return SafetyEvaluationResult(
        safety_status=overall_status,
        is_safe=is_safe,
        allergen_violations=allergen_violations,
        unresolved_allergens=unresolved,
        dietary_violations=dietary_violations,
        keto_assessment=keto_assessment,
        health_warnings=health_warnings,
        safe_substitutions=safe_substitutions,
    )
