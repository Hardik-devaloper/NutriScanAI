import asyncio
import logging
import os
import re

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.api.dependencies import get_current_user
from app.core.config import settings
from app.core.rate_limit import limiter
from app.db.session import get_db
from app.models.marketplace import (
    PartnerRestaurant,
    RestaurantCommissionEvent,
    RestaurantMember,
    RestaurantMenuItem,
    RestaurantOrder,
    RestaurantOrderItem,
    RestaurantOrderStatusHistory,
    utcnow,
)
from app.models.user import User
from app.schemas.marketplace import (
    MenuAvailabilityIn,
    MenuItemCreateIn,
    MenuItemUpdateIn,
    MenuPriceIn,
    MenuSearchIn,
    OrderCreateIn,
    RecommendationIn,
    RefundIn,
    StatusUpdateIn,
)
from app.schemas.nutrition import SafetyStatus
from app.schemas.recipe_generator import RecipeGenerationRequest
from app.services.ai_recipe_generator import (
    AIConfigurationError,
    AIProviderUnavailableError,
    AIQuotaExceededError,
    AIResponseParseError,
    AITimeoutError,
    build_anonymized_prompt,
    get_ai_provider,
    validate_and_enrich_recipe,
)
from app.services.allergy_safety import evaluate_allergy_safety
from app.services.sync_engine import to_aware_utc

router = APIRouter()
logger = logging.getLogger("nutriscan.marketplace")

TRANSITIONS: dict[str, set[str]] = {
    "PLACED": {"ACCEPTED", "REJECTED", "CANCELLED"},
    "ACCEPTED": {"PREPARING"},
    "PREPARING": {"READY_FOR_PICKUP", "OUT_FOR_DELIVERY"},
    "READY_FOR_PICKUP": {"DELIVERED"},
    "OUT_FOR_DELIVERY": {"DELIVERED"},
    "REJECTED": set(),
    "CANCELLED": set(),
    "DELIVERED": set(),
}


def demo_mode() -> bool:
    """Demo mode is strictly disabled in production regardless of env flags."""
    if settings.is_production:
        return False
    env_val = os.getenv("SMARTMEAL_DEMO_MODE")
    if env_val is not None:
        return env_val.strip().lower() in {"1", "true", "yes"}
    return bool(settings.smartmeal_demo_mode)


def _iso_utc(dt) -> str:
    aware = to_aware_utc(dt)
    return aware.isoformat() if aware is not None else ""


def _norm_meal_type(value: str | None) -> str | None:
    if not value:
        return None
    cleaned = value.strip().lower()
    if cleaned in {"any", "all"}:
        return None
    if cleaned == "snacks":
        return "snack"
    return cleaned


def _norm_diet(value: str | None) -> str | None:
    if not value:
        return None
    cleaned = value.strip().lower().replace("-", "_").replace(" ", "_")
    mapping = {
        "any": None,
        "any_diet": None,
        "omnivore": None,
        "veg": "vegetarian",
        "vegetarian": "vegetarian",
        "vegan": "vegan",
        "eggitarian": "eggitarian",
        "eggetarian": "eggitarian",
        "non_veg": "non_vegetarian",
        "non_vegetarian": "non_vegetarian",
        "nonveg": "non_vegetarian",
    }
    return mapping.get(cleaned, cleaned)


def _norm_nutrition_pref(value: str | None) -> str:
    if not value:
        return "balanced"
    return value.strip().lower().replace("-", "_").replace(" ", "_")


def _matches_nutrition_pref(item: RestaurantMenuItem, pref: str) -> bool:
    nutrition = item.nutrition or {}
    protein = float(nutrition.get("protein", 0) or 0)
    calories = float(nutrition.get("calories", 0) or 0)
    fiber = float(nutrition.get("fiber", 0) or 0)
    if pref == "high_protein":
        return protein >= 20
    if pref in {"low_calorie", "lower_calorie"}:
        return 0 < calories <= 400
    if pref in {"high_fibre", "high_fiber", "higher_fibre", "higher_fiber"}:
        return fiber >= 6
    if pref in {"vegetarian_protein", "veg_protein"}:
        return item.diet in {"vegetarian", "vegan", "eggitarian"} and protein >= 15
    return True


def _matches_ingredients(item: RestaurantMenuItem, terms: set[str]) -> set[str]:
    if not terms:
        return set()
    ing_lower = [str(x).strip().lower() for x in (item.ingredients or []) if str(x).strip()]
    matched: set[str] = set()
    for term in terms:
        if any(term == ing or term in ing for ing in ing_lower):
            matched.add(term)
    return matched


def _evaluate_dish_safety(
    item: RestaurantMenuItem,
    active_allergies: list[str],
    excluded_ingredients: list[str],
) -> dict:
    """
    Conservative allergy & exclusion evaluator for restaurant menu items.

    Never claims a dish is guaranteed allergen-free.
    If ingredients are missing/unknown, marks the dish 'unverified' and safe=False.
    """
    ingredients = [str(x).strip() for x in (item.ingredients or []) if str(x).strip()]
    allergens = [str(x).strip() for x in (item.allergens or []) if str(x).strip()]
    clean_allergies = [str(a).strip() for a in active_allergies if str(a).strip()]
    clean_excluded = [str(e).strip().lower() for e in excluded_ingredients if str(e).strip()]

    if not ingredients:
        return {
            "allergy_safety_status": "unverified",
            "allergy_safe": False,
            "allergy_warnings": [
                "Menu ingredients are not listed; verify allergens directly with the restaurant."
            ],
        }

    warnings: list[str] = []
    # 1. Check declared allergens & ingredients against user allergy taxonomy
    if clean_allergies:
        combined_tokens = ingredients + allergens
        safety_status, violations, unresolved = evaluate_allergy_safety(
            combined_tokens, clean_allergies
        )
        if safety_status == SafetyStatus.UNSAFE or violations:
            reasons = [v.reason for v in violations[:5]]
            return {
                "allergy_safety_status": "unsafe",
                "allergy_safe": False,
                "allergy_warnings": reasons,
            }
        if safety_status == SafetyStatus.UNRESOLVED or unresolved:
            return {
                "allergy_safety_status": "unverified",
                "allergy_safe": False,
                "allergy_warnings": [
                    f"Not verified for declared allergy: {'; '.join(unresolved[:3])}"
                ],
            }

    # 2. Check excluded ingredients using whole-word match
    for excl in clean_excluded:
        pattern = r"\b" + re.escape(excl) + r"\b"
        for tok in ingredients + allergens:
            if re.search(pattern, tok.lower()):
                warnings.append(f"Contains excluded ingredient '{excl}' ({tok}).")
                return {
                    "allergy_safety_status": "unsafe",
                    "allergy_safe": False,
                    "allergy_warnings": warnings,
                }

    if clean_allergies or clean_excluded:
        return {
            "allergy_safety_status": "no_declared_match",
            "allergy_safe": True,
            "allergy_warnings": [
                "No match found in declared ingredients. Cross-contact is possible; confirm with the restaurant."
            ],
        }

    return {
        "allergy_safety_status": "not_checked",
        "allergy_safe": True,
        "allergy_warnings": [],
    }


def _scope():
    return PartnerRestaurant.is_demo.is_(demo_mode())


def _order_scope():
    return RestaurantOrder.restaurant_id.in_(select(PartnerRestaurant.id).where(_scope()))


def _restaurant(db: Session, restaurant_id: int) -> PartnerRestaurant:
    restaurant = db.scalar(
        select(PartnerRestaurant)
        .options(selectinload(PartnerRestaurant.menu_items))
        .where(
            PartnerRestaurant.id == restaurant_id,
            PartnerRestaurant.is_active.is_(True),
            _scope(),
        )
    )
    if restaurant is None:
        raise HTTPException(404, "Restaurant not found.")
    return restaurant


def _owner_restaurant(db: Session, user: User) -> PartnerRestaurant:
    restaurant = db.scalar(
        select(PartnerRestaurant)
        .join(RestaurantMember)
        .options(selectinload(PartnerRestaurant.menu_items))
        .where(
            RestaurantMember.user_id == user.id,
            RestaurantMember.is_active.is_(True),
            RestaurantMember.role.in_(["owner", "manager"]),
            PartnerRestaurant.is_active.is_(True),
            _scope(),
        )
    )
    if restaurant is None:
        raise HTTPException(403, "No active restaurant is assigned to this account.")
    return restaurant


def _menu_json(
    item: RestaurantMenuItem,
    *,
    active_allergies: list[str] | None = None,
    excluded_ingredients: list[str] | None = None,
    include_restaurant: bool = False,
) -> dict:
    safety = _evaluate_dish_safety(
        item,
        active_allergies or [],
        excluded_ingredients or [],
    )
    data = {
        "id": item.id,
        "restaurant_id": item.restaurant_id,
        "name": item.name,
        "description": item.description,
        "price_paise": item.price_paise,
        "ingredients": list(item.ingredients or []),
        "allergens": list(item.allergens or []),
        "nutrition": dict(item.nutrition or {}),
        "nutrition_status": item.nutrition_status,
        "diet": item.diet,
        "meal_types": list(item.meal_types or []),
        "prep_minutes": item.prep_minutes,
        "is_available": bool(item.is_available and item.is_active),
        **safety,
    }
    if include_restaurant and item.restaurant is not None:
        data.update(
            {
                "restaurant_name": item.restaurant.name,
                "cuisine": item.restaurant.cuisine,
                "is_demo": item.restaurant.is_demo,
                "restaurant_is_open": item.restaurant.is_open,
                "pickup_enabled": item.restaurant.pickup_enabled,
            }
        )
    return data


def _restaurant_json(r: PartnerRestaurant, *, include_menu: bool = False) -> dict:
    return {
        "id": r.id,
        "name": r.name,
        "slug": r.slug,
        "description": r.description,
        "cuisine": r.cuisine,
        "location_label": r.location_label,
        "logo_url": r.logo_url,
        "is_demo": r.is_demo,
        "is_open": r.is_open,
        "delivery_enabled": r.delivery_enabled,
        "pickup_enabled": r.pickup_enabled,
        "prep_minutes": r.prep_minutes,
        "minimum_order_paise": r.minimum_order_paise,
        "schedule": r.schedule,
        "menu_items": (
            [_menu_json(m) for m in sorted(r.menu_items, key=lambda x: x.id) if m.is_active]
            if include_menu
            else []
        ),
    }


def _order_json(order: RestaurantOrder, *, owner: bool = False, include_timeline: bool = False) -> dict:
    restaurant = order.restaurant
    result = {
        "id": order.id,
        "order_number": f"SM-{order.id:05d}",
        "status": order.status,
        "fulfillment": order.fulfillment,
        "restaurant_id": order.restaurant_id,
        "restaurant_name": restaurant.name if restaurant else "",
        "subtotal_paise": order.subtotal_paise,
        "delivery_paise": order.delivery_paise,
        "total_paise": order.total_paise,
        "payment_method": order.payment_method,
        "payment_status": order.payment_status,
        "rejection_reason": order.rejection_reason,
        "created_at": _iso_utc(order.created_at),
        "updated_at": _iso_utc(order.updated_at),
        "items": [
            {
                "name": i.name_snapshot,
                "quantity": i.quantity,
                "unit_price_paise": i.unit_price_paise,
                "line_total_paise": i.unit_price_paise * i.quantity,
                "nutrition": dict(i.nutrition_snapshot or {}),
                "nutrition_status": i.nutrition_status_snapshot,
                "ingredients": list(i.ingredients_snapshot or []),
                "allergens": list(i.allergens_snapshot or []),
            }
            for i in order.items
        ],
    }
    if owner:
        result.update(
            {
                "customer_name": order.customer_name,
                "customer_phone": order.customer_phone,
                "address": order.address,
                "instructions": order.instructions,
                "commission_rate_bps": order.commission_rate_bps,
                "commission_paise": order.commission_paise,
                "commission_status": order.commission_status,
            }
        )
    if include_timeline:
        history_sorted = sorted(order.history, key=lambda h: (h.created_at, h.id))
        result["timeline"] = [
            {
                "from_status": h.from_status,
                "status": h.to_status,
                "created_at": _iso_utc(h.created_at),
                "reason": h.reason,
            }
            for h in history_sorted
        ]
    return result


def _run_menu_search(
    db: Session,
    *,
    ingredients: list[str],
    cuisine: str | None,
    diet: str | None,
    max_price: int | None,
    meal_type: str | None,
    nutrition_preference: str | None,
    allergies: list[str],
    excluded_ingredients: list[str],
    limit: int = 50,
    offset: int = 0,
) -> list[dict]:
    stmt = (
        select(RestaurantMenuItem)
        .join(PartnerRestaurant)
        .options(selectinload(RestaurantMenuItem.restaurant))
        .where(
            PartnerRestaurant.is_active.is_(True),
            PartnerRestaurant.is_open.is_(True),
            _scope(),
            RestaurantMenuItem.is_active.is_(True),
            RestaurantMenuItem.is_available.is_(True),
        )
    )
    if cuisine and cuisine.strip().lower() not in {"any", "any cuisine"}:
        stmt = stmt.where(PartnerRestaurant.cuisine.ilike(f"%{cuisine.strip()[:80]}%"))
    norm_diet = _norm_diet(diet)
    if norm_diet:
        stmt = stmt.where(RestaurantMenuItem.diet == norm_diet)
    if max_price is not None:
        stmt = stmt.where(RestaurantMenuItem.price_paise <= max_price * 100)

    found = db.scalars(stmt.order_by(RestaurantMenuItem.id)).all()
    norm_meal = _norm_meal_type(meal_type)
    pref = _norm_nutrition_pref(nutrition_preference)
    terms = {x.strip().lower() for x in ingredients if x and x.strip()}

    results: list[dict] = []
    for item in found:
        if norm_meal:
            item_meals = {_norm_meal_type(m) for m in (item.meal_types or [])}
            if norm_meal not in item_meals:
                continue
        if not _matches_nutrition_pref(item, pref):
            continue
        if terms and not _matches_ingredients(item, terms):
            continue
        serialized = _menu_json(
            item,
            active_allergies=allergies,
            excluded_ingredients=excluded_ingredients,
            include_restaurant=True,
        )
        # Never return a dish violating declared allergies/exclusions as a safe match
        if (allergies or excluded_ingredients) and serialized["allergy_safety_status"] == "unsafe":
            continue
        results.append(serialized)

    return results[offset : offset + limit]


@router.get("/restaurants")
def list_restaurants(
    include_menu: bool = True,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
    db: Session = Depends(get_db),
):
    rows = db.scalars(
        select(PartnerRestaurant)
        .options(selectinload(PartnerRestaurant.menu_items))
        .where(PartnerRestaurant.is_active.is_(True), _scope())
        .order_by(PartnerRestaurant.id)
        .offset(offset)
        .limit(limit)
    ).all()
    return [_restaurant_json(r, include_menu=include_menu) for r in rows]


@router.get("/restaurants/{restaurant_id}")
def get_restaurant(restaurant_id: int, db: Session = Depends(get_db)):
    r = _restaurant(db, restaurant_id)
    return _restaurant_json(r, include_menu=True)


@router.get("/restaurants/{restaurant_id}/menu")
def restaurant_menu(restaurant_id: int, db: Session = Depends(get_db)):
    r = _restaurant(db, restaurant_id)
    return [_menu_json(m) for m in sorted(r.menu_items, key=lambda x: x.id) if m.is_active]


@router.get("/menu")
@router.get("/menu/search")
def search_menu(
    ingredients: Annotated[list[str], Query()] = [],
    cuisine: str | None = None,
    diet: str | None = None,
    max_price: Annotated[int | None, Query(ge=0)] = None,
    meal_type: str | None = None,
    nutrition_preference: str | None = None,
    allergies: Annotated[list[str], Query()] = [],
    excluded_ingredients: Annotated[list[str], Query()] = [],
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
    db: Session = Depends(get_db),
):
    return _run_menu_search(
        db,
        ingredients=ingredients,
        cuisine=cuisine,
        diet=diet,
        max_price=max_price,
        meal_type=meal_type,
        nutrition_preference=nutrition_preference,
        allergies=allergies,
        excluded_ingredients=excluded_ingredients,
        limit=limit,
        offset=offset,
    )


@router.get("/menu/{menu_item_id}")
def get_menu_item(
    menu_item_id: int,
    allergies: Annotated[list[str], Query()] = [],
    excluded_ingredients: Annotated[list[str], Query()] = [],
    db: Session = Depends(get_db),
):
    item = db.scalar(
        select(RestaurantMenuItem)
        .join(PartnerRestaurant)
        .options(selectinload(RestaurantMenuItem.restaurant))
        .where(
            RestaurantMenuItem.id == menu_item_id,
            RestaurantMenuItem.is_active.is_(True),
            PartnerRestaurant.is_active.is_(True),
            _scope(),
        )
    )
    if item is None:
        raise HTTPException(404, "Menu item not found.")
    return _menu_json(
        item,
        active_allergies=allergies,
        excluded_ingredients=excluded_ingredients,
        include_restaurant=True,
    )


@router.post("/search")
def search_marketplace(payload: MenuSearchIn, db: Session = Depends(get_db)):
    items = _run_menu_search(
        db,
        ingredients=payload.ingredients,
        cuisine=payload.cuisine,
        diet=payload.diet,
        max_price=payload.max_price,
        meal_type=payload.meal_type,
        nutrition_preference=payload.nutrition_preference,
        allergies=payload.allergies,
        excluded_ingredients=payload.excluded_ingredients,
        limit=payload.limit,
        offset=payload.offset,
    )
    return {
        "items": items,
        "count": len(items),
        "source": "active_database_menu",
        "is_demo_mode": demo_mode(),
    }


@router.post("/meal-recommendations")
@router.post("/recommendations")
async def meal_recommendations(
    payload: RecommendationIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if settings.rate_limit_enabled:
        allowed, retry_after = limiter.check_rate_limit(
            f"marketplace_recommend:user:{user.id}",
            settings.rate_limit_recipe_requests,
            settings.rate_limit_recipe_window_seconds,
        )
        if not allowed:
            raise HTTPException(
                429,
                "Meal recommendation limit reached. Please retry shortly.",
                headers={"Retry-After": str(retry_after)},
            )

    terms = {x.strip().lower() for x in payload.ingredients if x.strip()}
    rows = db.scalars(
        select(RestaurantMenuItem)
        .join(PartnerRestaurant)
        .options(selectinload(RestaurantMenuItem.restaurant))
        .where(
            PartnerRestaurant.is_active.is_(True),
            PartnerRestaurant.is_open.is_(True),
            _scope(),
            RestaurantMenuItem.is_active.is_(True),
            RestaurantMenuItem.is_available.is_(True),
            RestaurantMenuItem.price_paise <= payload.max_price * 100,
        )
    ).all()

    profile = user.profile if user.profile and user.profile.onboarding_completed else None
    profile_allergies = [str(x).strip() for x in (profile.allergies or [])] if profile else []
    active_allergies = list(dict.fromkeys(profile_allergies + [a.strip() for a in payload.allergies if a.strip()]))
    excluded = [e.strip() for e in payload.excluded_ingredients if e.strip()]

    selected_diet = _norm_diet(payload.diet)
    if selected_diet is None and profile and profile.dietary_preference in {"vegetarian", "vegan", "eggitarian"}:
        selected_diet = profile.dietary_preference
    norm_meal = _norm_meal_type(payload.meal_type)
    pref = _norm_nutrition_pref(payload.nutrition_preference)
    cuisine_filter = (payload.cuisine or "").strip().lower()

    meals = []
    skipped_for_safety = 0
    for item in rows:
        matched = _matches_ingredients(item, terms)
        if not matched:
            continue
        if norm_meal:
            item_meals = {_norm_meal_type(m) for m in (item.meal_types or [])}
            if norm_meal not in item_meals:
                continue
        if selected_diet and item.diet != selected_diet:
            continue
        if cuisine_filter not in {"", "any cuisine", "any"}:
            if cuisine_filter not in item.restaurant.cuisine.lower():
                continue
        if not _matches_nutrition_pref(item, pref):
            continue

        safety = _evaluate_dish_safety(item, active_allergies, excluded)
        if (active_allergies or excluded) and not safety["allergy_safe"]:
            skipped_for_safety += 1
            continue

        protein = float((item.nutrition or {}).get("protein", 0) or 0)
        reason = (
            f"Matches {len(matched)} supplied ingredient(s); {protein:g} g protein per serving. "
            f"Nutrition is {item.nutrition_status}."
        )
        meals.append(
            {
                "id": item.id,
                "name": item.name,
                "description": item.description,
                "reason": reason,
                "menu_item_id": item.id,
                "restaurant_id": item.restaurant_id,
                "restaurant_name": item.restaurant.name,
                "cuisine": item.restaurant.cuisine,
                "price_paise": item.price_paise,
                "nutrition": dict(item.nutrition or {}),
                "nutrition_status": item.nutrition_status,
                "diet": item.diet,
                "ingredients": list(item.ingredients or []),
                "allergens": list(item.allergens or []),
                "prep_minutes": item.prep_minutes,
                **safety,
            }
        )

    meals.sort(
        key=lambda x: (
            -len(_matches_ingredients_from_list(x["ingredients"], terms)),
            -float(x["nutrition"].get("protein", 0) or 0),
            x["price_paise"],
        )
    )

    home_recipe = None
    ai_error: str | None = None
    recipe_request = RecipeGenerationRequest(
        available_ingredients=payload.ingredients,
        target_servings=1,
        meal_type=norm_meal or "lunch",
        cuisine_preference=payload.cuisine if cuisine_filter not in {"", "any cuisine", "any"} else "Indian",
        budget_tier="budget" if payload.max_price <= 150 else ("moderate" if payload.max_price <= 400 else "flexible"),
    )
    prompt, system_instruction = build_anonymized_prompt(recipe_request, profile)
    if selected_diet:
        system_instruction += f"\n7. REQUESTED DIET FILTER: Prefer strictly '{selected_diet}' dishes."
    if pref and pref not in {"balanced", "normal", "normal_meal"}:
        prompt += f"- Nutrition Preference: {pref.replace('_', ' ')}\n"
    if active_allergies or excluded:
        prompt += f"- Exclude These Allergens/Ingredients: {', '.join(active_allergies + excluded)}\n"

    try:
        raw_recipe, metadata = await asyncio.wait_for(
            get_ai_provider().generate_structured_recipe(prompt, system_instruction),
            timeout=max(1, min(int(settings.ai_timeout_seconds), 8)),
        )
        safe_recipe = validate_and_enrich_recipe(raw_recipe, profile, db, metadata)
        home_recipe = safe_recipe.model_dump(mode="json")
    except (TimeoutError, asyncio.TimeoutError):
        ai_error = "AITimeoutError"
        logger.info("SmartMeal recipe suggestion fallback type=AITimeoutError")
    except (
        AIConfigurationError,
        AIProviderUnavailableError,
        AIQuotaExceededError,
        AIResponseParseError,
        AITimeoutError,
    ) as exc:
        ai_error = type(exc).__name__
        logger.info("SmartMeal recipe suggestion fallback type=%s", ai_error)
    except Exception as exc:
        ai_error = type(exc).__name__
        logger.warning("SmartMeal recipe suggestion fallback type=%s", ai_error)

    return {
        "recommendations": meals[:20],
        "source": "active_database_menu",
        "skipped_for_safety": skipped_for_safety,
        "allergies_checked": active_allergies,
        "excluded_checked": excluded,
        "ai_available": home_recipe is not None,
        "ai_status": "ok" if home_recipe is not None else (ai_error or "unavailable"),
        "home_recipe": home_recipe,
        "message": (
            "Restaurant matches are always sourced from active database menu items. "
            "AI recipe suggestions are validated by NutriScan nutrition and allergy checks. "
            "Nutrition values are estimates unless marked verified."
        ),
    }


def _matches_ingredients_from_list(ingredients: list[str], terms: set[str]) -> set[str]:
    lower = [str(i).strip().lower() for i in ingredients if str(i).strip()]
    return {t for t in terms if any(t == ing or t in ing for ing in lower)}


@router.post("/orders", status_code=status.HTTP_201_CREATED)
def create_order(
    payload: OrderCreateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not demo_mode():
        raise HTTPException(
            503,
            "Live marketplace checkout is disabled until a real payment and fulfilment provider is configured.",
        )

    existing = db.scalar(
        select(RestaurantOrder)
        .options(selectinload(RestaurantOrder.items), selectinload(RestaurantOrder.restaurant))
        .where(
            RestaurantOrder.customer_id == user.id,
            RestaurantOrder.idempotency_key == payload.idempotency_key,
            _order_scope(),
        )
    )
    if existing:
        return _order_json(existing)

    restaurant = _restaurant(db, payload.restaurant_id)
    if not restaurant.is_open:
        raise HTTPException(409, "Restaurant is closed.")
    if payload.fulfillment == "delivery" and not restaurant.delivery_enabled:
        raise HTTPException(409, "Delivery is not available for this restaurant.")
    if payload.fulfillment == "pickup" and not restaurant.pickup_enabled:
        raise HTTPException(409, "Pickup is not available for this restaurant.")

    ids = [line.menu_item_id for line in payload.items]
    if len(ids) != len(set(ids)):
        raise HTTPException(422, "Each menu item must appear once; use quantity.")

    menu = db.scalars(
        select(RestaurantMenuItem).where(
            RestaurantMenuItem.restaurant_id == restaurant.id,
            RestaurantMenuItem.id.in_(ids),
            RestaurantMenuItem.is_active.is_(True),
            RestaurantMenuItem.is_available.is_(True),
        )
    ).all()
    by_id = {m.id: m for m in menu}
    if len(by_id) != len(ids):
        raise HTTPException(409, "A menu item is unavailable or does not belong to this restaurant.")

    subtotal = sum(by_id[line.menu_item_id].price_paise * line.quantity for line in payload.items)
    if subtotal < restaurant.minimum_order_paise:
        raise HTTPException(409, "Order is below the restaurant minimum.")
    if payload.fulfillment == "delivery" and not (payload.address or "").strip():
        raise HTTPException(422, "A delivery address is required.")

    customer_name = (
        payload.customer_name.strip()
        if payload.customer_name and payload.customer_name.strip()
        else (user.full_name or "Customer")
    )
    order = RestaurantOrder(
        customer_id=user.id,
        restaurant_id=restaurant.id,
        idempotency_key=payload.idempotency_key,
        fulfillment=payload.fulfillment,
        customer_name=customer_name[:100],
        customer_phone=payload.customer_phone.strip(),
        address=payload.address.strip() if payload.address else None,
        instructions=payload.instructions.strip(),
        subtotal_paise=subtotal,
        delivery_paise=0,
        total_paise=subtotal,
        payment_method="demo",
        payment_status="DEMO_AUTHORIZED",
        commission_rate_bps=settings.marketplace_commission_rate_bps,
    )
    order.items = [
        RestaurantOrderItem(
            menu_item_id=m.id,
            name_snapshot=m.name,
            unit_price_paise=m.price_paise,
            quantity=line.quantity,
            nutrition_snapshot=dict(m.nutrition or {}),
            nutrition_status_snapshot=m.nutrition_status,
            ingredients_snapshot=list(m.ingredients or []),
            allergens_snapshot=list(m.allergens or []),
        )
        for line in payload.items
        for m in [by_id[line.menu_item_id]]
    ]
    order.history.append(
        RestaurantOrderStatusHistory(
            actor_user_id=user.id,
            from_status=None,
            to_status="PLACED",
        )
    )
    try:
        db.add(order)
        db.commit()
    except IntegrityError:
        db.rollback()
        duplicate = db.scalar(
            select(RestaurantOrder)
            .options(selectinload(RestaurantOrder.items), selectinload(RestaurantOrder.restaurant))
            .where(
                RestaurantOrder.customer_id == user.id,
                RestaurantOrder.idempotency_key == payload.idempotency_key,
                _order_scope(),
            )
        )
        if duplicate:
            return _order_json(duplicate)
        raise
    db.refresh(order)
    return _order_json(order)


@router.get("/orders")
def customer_orders(
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = db.scalars(
        select(RestaurantOrder)
        .options(selectinload(RestaurantOrder.items), selectinload(RestaurantOrder.restaurant))
        .where(RestaurantOrder.customer_id == user.id, _order_scope())
        .order_by(RestaurantOrder.created_at.desc(), RestaurantOrder.id.desc())
        .offset(offset)
        .limit(limit)
    ).all()
    return {"items": [_order_json(o) for o in rows]}


@router.get("/orders/{order_id}")
def customer_order(
    order_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    order = db.scalar(
        select(RestaurantOrder)
        .options(
            selectinload(RestaurantOrder.items),
            selectinload(RestaurantOrder.restaurant),
            selectinload(RestaurantOrder.history),
        )
        .where(
            RestaurantOrder.id == order_id,
            RestaurantOrder.customer_id == user.id,
            _order_scope(),
        )
    )
    if order is None:
        raise HTTPException(404, "Order not found.")
    return _order_json(order, include_timeline=True)


@router.post("/orders/{order_id}/cancel")
def cancel_order(
    order_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    order = db.scalar(
        select(RestaurantOrder)
        .where(
            RestaurantOrder.id == order_id,
            RestaurantOrder.customer_id == user.id,
            _order_scope(),
        )
        .with_for_update()
    )
    if order is None:
        raise HTTPException(404, "Order not found.")
    if "CANCELLED" not in TRANSITIONS.get(order.status, set()):
        raise HTTPException(409, "This order can no longer be cancelled.")
    order.status = "CANCELLED"
    order.updated_at = utcnow()
    order.payment_status = "DEMO_VOIDED"
    order.commission_status = "not_earned"
    order.commission_paise = 0
    order.history.append(
        RestaurantOrderStatusHistory(
            actor_user_id=user.id,
            from_status="PLACED",
            to_status="CANCELLED",
        )
    )
    db.commit()
    return {"id": order.id, "status": order.status, "payment_status": order.payment_status}


@router.get("/restaurant/orders")
def owner_orders(
    status_filter: Annotated[str | None, Query(alias="status")] = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 200,
    offset: Annotated[int, Query(ge=0)] = 0,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    restaurant = _owner_restaurant(db, user)
    stmt = (
        select(RestaurantOrder)
        .options(
            selectinload(RestaurantOrder.items),
            selectinload(RestaurantOrder.restaurant),
            selectinload(RestaurantOrder.history),
        )
        .where(RestaurantOrder.restaurant_id == restaurant.id)
    )
    if status_filter:
        stmt = stmt.where(RestaurantOrder.status == status_filter.strip().upper())
    rows = db.scalars(
        stmt.order_by(RestaurantOrder.created_at.desc(), RestaurantOrder.id.desc())
        .offset(offset)
        .limit(limit)
    ).all()
    return {
        "restaurant": {"id": restaurant.id, "name": restaurant.name, "is_open": restaurant.is_open},
        "items": [_order_json(o, owner=True, include_timeline=True) for o in rows],
    }


@router.get("/restaurant/orders/{order_id}")
def owner_order_detail(
    order_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    restaurant = _owner_restaurant(db, user)
    order = db.scalar(
        select(RestaurantOrder)
        .options(
            selectinload(RestaurantOrder.items),
            selectinload(RestaurantOrder.restaurant),
            selectinload(RestaurantOrder.history),
        )
        .where(
            RestaurantOrder.id == order_id,
            RestaurantOrder.restaurant_id == restaurant.id,
        )
    )
    if order is None:
        raise HTTPException(404, "Order not found.")
    return _order_json(order, owner=True, include_timeline=True)


@router.patch("/restaurant/orders/{order_id}/status")
def update_order_status(
    order_id: int,
    payload: StatusUpdateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    restaurant = _owner_restaurant(db, user)
    order = db.scalar(
        select(RestaurantOrder)
        .options(selectinload(RestaurantOrder.commission_events))
        .where(
            RestaurantOrder.id == order_id,
            RestaurantOrder.restaurant_id == restaurant.id,
        )
        .with_for_update()
    )
    if order is None:
        raise HTTPException(404, "Order not found.")
    if payload.status not in TRANSITIONS.get(order.status, set()):
        raise HTTPException(409, f"Invalid transition from {order.status} to {payload.status}.")
    if payload.status == "REJECTED" and not (payload.reason or "").strip():
        raise HTTPException(422, "A rejection reason is required.")
    if payload.status == "READY_FOR_PICKUP" and order.fulfillment != "pickup":
        raise HTTPException(409, "This order is not a pickup order.")
    if payload.status == "OUT_FOR_DELIVERY" and order.fulfillment != "delivery":
        raise HTTPException(409, "This order is not a delivery order.")

    before = order.status
    order.status = payload.status
    order.rejection_reason = payload.reason.strip() if payload.status == "REJECTED" and payload.reason else None
    order.updated_at = utcnow()

    if payload.status == "DELIVERED":
        order.commission_paise = (order.subtotal_paise * order.commission_rate_bps + 5000) // 10000
        order.commission_status = "earned"
        order.payment_status = "DEMO_COMPLETED"
        has_completion = any(ev.event_key == "completion" for ev in order.commission_events)
        if not has_completion:
            order.commission_events.append(
                RestaurantCommissionEvent(
                    event_key="completion",
                    event_type="earned",
                    amount_paise=order.commission_paise,
                    rate_bps=order.commission_rate_bps,
                )
            )
    elif payload.status in {"REJECTED", "CANCELLED"}:
        order.commission_paise = 0
        order.commission_status = "not_earned"
        if order.payment_method == "demo":
            order.payment_status = "DEMO_VOIDED"

    order.history.append(
        RestaurantOrderStatusHistory(
            actor_user_id=user.id,
            from_status=before,
            to_status=payload.status,
            reason=payload.reason.strip() if payload.reason else None,
        )
    )
    db.commit()
    return {
        "id": order.id,
        "status": order.status,
        "payment_status": order.payment_status,
        "commission_paise": order.commission_paise,
        "commission_status": order.commission_status,
        "message": "Order status updated; payment is simulated and no funds were transferred.",
    }


@router.post("/restaurant/orders/{order_id}/refund")
def refund_order(
    order_id: int,
    payload: RefundIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    restaurant = _owner_restaurant(db, user)
    order = db.scalar(
        select(RestaurantOrder)
        .options(selectinload(RestaurantOrder.commission_events))
        .where(
            RestaurantOrder.id == order_id,
            RestaurantOrder.restaurant_id == restaurant.id,
        )
        .with_for_update()
    )
    if order is None:
        raise HTTPException(404, "Order not found.")
    if order.status != "DELIVERED" or order.payment_status == "DEMO_REFUNDED":
        raise HTTPException(409, "Only a completed, unrefunded order can be refunded.")

    order.payment_status = "DEMO_REFUNDED"
    order.commission_status = "reversed"
    order.updated_at = utcnow()

    has_reversal = any(ev.event_key == "refund" for ev in order.commission_events)
    if not has_reversal:
        order.commission_events.append(
            RestaurantCommissionEvent(
                event_key="refund",
                event_type="reversal",
                amount_paise=-order.commission_paise,
                rate_bps=order.commission_rate_bps,
            )
        )
    order.history.append(
        RestaurantOrderStatusHistory(
            actor_user_id=user.id,
            from_status="DELIVERED",
            to_status="DELIVERED",
            reason=f"Simulated refund: {payload.reason.strip()}",
        )
    )
    db.commit()
    return {
        "id": order.id,
        "payment_status": order.payment_status,
        "commission_status": order.commission_status,
        "refunded_paise": order.total_paise,
        "message": "Simulated refund only; no payment gateway transaction occurred.",
    }


@router.get("/restaurant/dashboard")
def owner_dashboard(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    restaurant = _owner_restaurant(db, user)
    completed_subtotal = (
        db.scalar(
            select(func.coalesce(func.sum(RestaurantOrder.subtotal_paise), 0)).where(
                RestaurantOrder.restaurant_id == restaurant.id,
                RestaurantOrder.status == "DELIVERED",
                RestaurantOrder.payment_status != "DEMO_REFUNDED",
            )
        )
        or 0
    )
    refunded_total = (
        db.scalar(
            select(func.coalesce(func.sum(RestaurantOrder.total_paise), 0)).where(
                RestaurantOrder.restaurant_id == restaurant.id,
                RestaurantOrder.payment_status == "DEMO_REFUNDED",
            )
        )
        or 0
    )
    refunded_orders = (
        db.scalar(
            select(func.count(RestaurantOrder.id)).where(
                RestaurantOrder.restaurant_id == restaurant.id,
                RestaurantOrder.payment_status == "DEMO_REFUNDED",
            )
        )
        or 0
    )
    commission = (
        db.scalar(
            select(func.coalesce(func.sum(RestaurantCommissionEvent.amount_paise), 0))
            .join(RestaurantOrder, RestaurantCommissionEvent.order_id == RestaurantOrder.id)
            .where(
                RestaurantOrder.restaurant_id == restaurant.id,
                RestaurantOrder.status == "DELIVERED",
            )
        )
        or 0
    )
    counts = db.execute(
        select(RestaurantOrder.status, func.count())
        .where(RestaurantOrder.restaurant_id == restaurant.id)
        .group_by(RestaurantOrder.status)
    ).all()
    status_counts = {s: c for s, c in counts}
    total_orders = sum(status_counts.values())
    pending_orders = status_counts.get("PLACED", 0)
    completed_orders = status_counts.get("DELIVERED", 0)
    active_orders = (
        status_counts.get("ACCEPTED", 0)
        + status_counts.get("PREPARING", 0)
        + status_counts.get("READY_FOR_PICKUP", 0)
        + status_counts.get("OUT_FOR_DELIVERY", 0)
    )
    return {
        "restaurant": {
            "id": restaurant.id,
            "name": restaurant.name,
            "cuisine": restaurant.cuisine,
            "is_open": restaurant.is_open,
            "is_demo": restaurant.is_demo,
        },
        "total_orders": total_orders,
        "pending_orders": pending_orders,
        "active_orders": active_orders,
        "completed_orders": completed_orders,
        "refunded_orders": refunded_orders,
        "refunded_paise": refunded_total,
        "commission_rate_bps": settings.marketplace_commission_rate_bps,
        "completed_food_subtotal_paise": completed_subtotal,
        "platform_commission_paise": commission,
        "restaurant_proceeds_paise": completed_subtotal - commission,
        "status_counts": status_counts,
    }


@router.get("/restaurant/menu")
def owner_menu(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    restaurant = _owner_restaurant(db, user)
    items = sorted(
        (m for m in restaurant.menu_items if m.is_active),
        key=lambda x: x.id,
    )
    return {
        "restaurant": {"id": restaurant.id, "name": restaurant.name, "is_open": restaurant.is_open},
        "items": [_menu_json(m) for m in items],
    }


@router.post("/restaurant/menu", status_code=status.HTTP_201_CREATED)
def create_menu_item(
    payload: MenuItemCreateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    restaurant = _owner_restaurant(db, user)
    item = RestaurantMenuItem(
        restaurant_id=restaurant.id,
        name=payload.name,
        description=payload.description.strip(),
        price_paise=payload.price_paise,
        ingredients=[x.strip() for x in payload.ingredients if x.strip()],
        allergens=[x.strip() for x in payload.allergens if x.strip()],
        nutrition=dict(payload.nutrition),
        nutrition_status=payload.nutrition_status,
        diet=payload.diet,
        meal_types=list(dict.fromkeys(payload.meal_types)),
        prep_minutes=payload.prep_minutes,
        is_available=payload.is_available,
        is_active=True,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return _menu_json(item)


@router.patch("/restaurant/menu/{item_id}")
def update_menu_item(
    item_id: int,
    payload: MenuItemUpdateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    restaurant = _owner_restaurant(db, user)
    item = db.scalar(
        select(RestaurantMenuItem).where(
            RestaurantMenuItem.id == item_id,
            RestaurantMenuItem.restaurant_id == restaurant.id,
            RestaurantMenuItem.is_active.is_(True),
        )
    )
    if item is None:
        raise HTTPException(404, "Menu item not found.")
    if payload.name is not None:
        item.name = payload.name.strip()
    if payload.description is not None:
        item.description = payload.description.strip()
    if payload.price_paise is not None:
        item.price_paise = payload.price_paise
    if payload.ingredients is not None:
        item.ingredients = [x.strip() for x in payload.ingredients if x.strip()]
    if payload.allergens is not None:
        item.allergens = [x.strip() for x in payload.allergens if x.strip()]
    if payload.nutrition is not None:
        item.nutrition = dict(payload.nutrition)
    if payload.nutrition_status is not None:
        item.nutrition_status = payload.nutrition_status
    if payload.diet is not None:
        item.diet = payload.diet
    if payload.meal_types is not None:
        item.meal_types = list(dict.fromkeys(payload.meal_types))
    if payload.prep_minutes is not None:
        item.prep_minutes = payload.prep_minutes
    if payload.is_available is not None:
        item.is_available = payload.is_available
    item.updated_at = utcnow()
    db.commit()
    db.refresh(item)
    return _menu_json(item)


@router.patch("/restaurant/menu/{item_id}/availability")
def set_availability(
    item_id: int,
    payload: MenuAvailabilityIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    restaurant = _owner_restaurant(db, user)
    item = db.scalar(
        select(RestaurantMenuItem).where(
            RestaurantMenuItem.id == item_id,
            RestaurantMenuItem.restaurant_id == restaurant.id,
            RestaurantMenuItem.is_active.is_(True),
        )
    )
    if item is None:
        raise HTTPException(404, "Menu item not found.")
    item.is_available = payload.is_available
    item.updated_at = utcnow()
    db.commit()
    return _menu_json(item)


@router.patch("/restaurant/menu/{item_id}/price")
def set_price(
    item_id: int,
    payload: MenuPriceIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    restaurant = _owner_restaurant(db, user)
    item = db.scalar(
        select(RestaurantMenuItem).where(
            RestaurantMenuItem.id == item_id,
            RestaurantMenuItem.restaurant_id == restaurant.id,
            RestaurantMenuItem.is_active.is_(True),
        )
    )
    if item is None:
        raise HTTPException(404, "Menu item not found.")
    item.price_paise = payload.price_paise
    item.updated_at = utcnow()
    db.commit()
    return _menu_json(item)


@router.patch("/restaurant/open-status")
def set_open_status(
    is_open: bool = Query(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    restaurant = _owner_restaurant(db, user)
    restaurant.is_open = is_open
    db.commit()
    return {"restaurant_id": restaurant.id, "is_open": restaurant.is_open}
