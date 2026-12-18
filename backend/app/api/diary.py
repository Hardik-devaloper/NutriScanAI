from datetime import date, datetime, timezone
import datetime as dt
import json
from typing import Any, Dict, List, Optional
import uuid
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.dependencies import get_current_user
from app.db.session import get_db
from app.models.food import Food, MealEntry
from app.models.profile import UserProfile
from app.models.saved_recipe import SavedRecipe
from app.models.user import User
from app.schemas.diary import (
    DailyCalorieSummary,
    DailyDiarySummaryResponse,
    DailyNutrientSummary,
    MealEntryCreate,
    MealEntryResponse,
    MealEntrySyncItem,
    MealEntrySyncRequest,
    MealEntryUpdate,
    MealSectionSummary,
    MealType,
    MicronutrientSummaryItem,
)
from app.schemas.profile import estimate_daily_calories
from app.schemas.sync import SyncBatchResponse, SyncPullResponse
from app.services.nutrition_calculator import calculate_ingredient_nutrition
from app.services.sync_engine import (
    run_batch_sync,
    run_incremental_pull,
    to_aware_utc,
    to_naive_utc,
    utc_now_naive,
)

router = APIRouter(
    prefix="/api/v1/diary",
    tags=["diary"],
)


CANONICAL_MEAL_TYPES = [
    MealType.BREAKFAST.value,
    MealType.LUNCH.value,
    MealType.DINNER.value,
    MealType.SNACK.value,
]


def _resolve_matched_portion_id(food: Food, unit_name: str) -> Optional[int]:
    norm_unit = unit_name.lower().strip()
    for portion in food.portions:
        if portion.unit_name.lower().strip() == norm_unit:
            return portion.id
    return None


def _decode_extra_macros(raw: Optional[str]) -> Optional[Dict[str, float]]:
    if not raw:
        return None
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, dict):
            return {str(k): float(v) for k, v in parsed.items() if isinstance(v, (int, float))}
    except Exception:
        pass
    return None


def serialize_meal_entry(entry: MealEntry) -> MealEntryResponse:
    return MealEntryResponse(
        id=entry.id,
        user_id=entry.user_id,
        client_id=entry.client_id,
        entry_source=entry.entry_source,
        recipe_id=entry.recipe_id,
        date=entry.date,
        meal_type=entry.meal_type,
        food_id=entry.food_id,
        portion_id=entry.portion_id,
        food_name=entry.food_name,
        portion_unit=entry.portion_unit,
        portion_quantity=entry.portion_quantity,
        gram_weight_consumed=entry.gram_weight_consumed,
        calories=entry.calories,
        protein=entry.protein,
        carbs=entry.carbs,
        fat=entry.fat,
        fiber=entry.fiber,
        sugar=entry.sugar,
        sodium_mg=entry.sodium_mg,
        data_confidence=entry.data_confidence,
        extra_macros=_decode_extra_macros(entry.extra_macros_json),
        logged_at=to_aware_utc(entry.logged_at) or datetime.now(timezone.utc),
        created_at=to_aware_utc(entry.created_at) or datetime.now(timezone.utc),
        updated_at=to_aware_utc(entry.updated_at) or datetime.now(timezone.utc),
        deleted_at=to_aware_utc(entry.deleted_at),
    )


def _compute_entry_fields(
    *,
    db: Session,
    user_id: int,
    entry_in: MealEntryCreate,
) -> dict[str, Any]:
    """Resolve authoritative nutrition and metadata across catalog, recipe, custom, and scanned foods."""
    if entry_in.food_id is not None:
        food = db.scalar(
            select(Food)
            .options(selectinload(Food.portions))
            .where(Food.id == entry_in.food_id)
        )
        if food is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Catalog food with ID {entry_in.food_id} not found.",
            )
        try:
            breakdown = calculate_ingredient_nutrition(
                food=food,
                quantity=entry_in.portion_quantity,
                unit=entry_in.portion_unit,
                preparation_state=entry_in.preparation_state,
            )
        except ValueError as err:
            raise HTTPException(
                status_code=getattr(status, "HTTP_422_UNPROCESSABLE_CONTENT", 422),
                detail=str(err),
            )
        return {
            "entry_source": "catalog",
            "food_id": food.id,
            "portion_id": _resolve_matched_portion_id(food, entry_in.portion_unit),
            "recipe_id": None,
            "food_name": food.name,
            "gram_weight_consumed": breakdown.gram_weight,
            "calories": breakdown.calories,
            "protein": breakdown.protein,
            "carbs": breakdown.carbs,
            "fat": breakdown.fat,
            "fiber": breakdown.fiber,
            "sugar": breakdown.sugar,
            "sodium_mg": breakdown.sodium_mg,
            "data_confidence": food.data_confidence or "verified",
        }

    if entry_in.recipe_id is not None:
        recipe = db.scalar(
            select(SavedRecipe).where(
                SavedRecipe.id == entry_in.recipe_id,
                SavedRecipe.user_id == user_id,
                SavedRecipe.deleted_at.is_(None),
            )
        )
        if recipe is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Saved recipe with ID {entry_in.recipe_id} not found.",
            )
        nut: dict[str, Any] = {}
        try:
            nut = json.loads(recipe.nutrition_json or "{}")
        except Exception:
            nut = {}
        per_serving = nut.get("per_serving") if isinstance(nut.get("per_serving"), dict) else nut
        qty = entry_in.portion_quantity
        cal = entry_in.calories if entry_in.calories is not None else float(per_serving.get("calories") or 0.0) * qty
        pro = entry_in.protein if entry_in.protein is not None else float(per_serving.get("protein_g") or per_serving.get("protein") or 0.0) * qty
        crb = entry_in.carbs if entry_in.carbs is not None else float(per_serving.get("carbs_g") or per_serving.get("carbs") or 0.0) * qty
        fat = entry_in.fat if entry_in.fat is not None else float(per_serving.get("fat_g") or per_serving.get("fat") or 0.0) * qty
        fib = entry_in.fiber if entry_in.fiber is not None else (
            float(per_serving["fiber_g"]) * qty if per_serving.get("fiber_g") is not None else None
        )
        sug = entry_in.sugar if entry_in.sugar is not None else (
            float(per_serving["sugar_g"]) * qty if per_serving.get("sugar_g") is not None else None
        )
        sod = entry_in.sodium_mg if entry_in.sodium_mg is not None else (
            float(per_serving["sodium_mg"]) * qty if per_serving.get("sodium_mg") is not None else None
        )
        grams = entry_in.gram_weight_consumed or max(1.0, 250.0 * qty)
        return {
            "entry_source": "recipe",
            "food_id": None,
            "portion_id": None,
            "recipe_id": recipe.id,
            "food_name": (entry_in.food_name or recipe.title).strip(),
            "gram_weight_consumed": round(grams, 2),
            "calories": round(cal, 2),
            "protein": round(pro, 2),
            "carbs": round(crb, 2),
            "fat": round(fat, 2),
            "fiber": round(fib, 2) if fib is not None else None,
            "sugar": round(sug, 2) if sug is not None else None,
            "sodium_mg": round(sod, 2) if sod is not None else None,
            "data_confidence": entry_in.data_confidence or "recipe_derived",
        }

    # Custom or scanned food entry
    source = entry_in.entry_source if entry_in.entry_source in ("custom", "scanned") else "custom"
    grams = entry_in.gram_weight_consumed or max(1.0, round(100.0 * entry_in.portion_quantity, 2))
    return {
        "entry_source": source,
        "food_id": None,
        "portion_id": None,
        "recipe_id": None,
        "food_name": (entry_in.food_name or "Custom Food").strip(),
        "gram_weight_consumed": grams,
        "calories": round(entry_in.calories or 0.0, 2),
        "protein": round(entry_in.protein or 0.0, 2),
        "carbs": round(entry_in.carbs or 0.0, 2),
        "fat": round(entry_in.fat or 0.0, 2),
        "fiber": entry_in.fiber,
        "sugar": entry_in.sugar,
        "sodium_mg": entry_in.sodium_mg,
        "data_confidence": entry_in.data_confidence or ("scanned" if source == "scanned" else "user_provided"),
    }


@router.post(
    "/entries",
    response_model=MealEntryResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Log a verified, custom, scanned, or recipe meal entry for the authenticated user",
)
def create_diary_entry(
    entry_in: MealEntryCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MealEntryResponse:
    """
    Log a meal entry in the authenticated user's diary.
    - Supports catalog foods, user-owned saved recipes, scanned foods, and custom foods.
    - Enforces idempotency when client_id is provided.
    - Strictly associates with current_user.id.
    """
    cid = (entry_in.client_id or str(uuid.uuid4())).strip()
    existing = db.scalar(
        select(MealEntry).where(
            MealEntry.user_id == current_user.id,
            MealEntry.client_id == cid,
        )
    )
    if existing is not None:
        return serialize_meal_entry(existing)

    resolved = _compute_entry_fields(db=db, user_id=current_user.id, entry_in=entry_in)
    entry_date = entry_in.date or datetime.now(timezone.utc).date()
    now_naive = utc_now_naive()
    logged_naive = to_naive_utc(entry_in.logged_at) or now_naive

    meal_entry = MealEntry(
        user_id=current_user.id,
        client_id=cid,
        entry_source=resolved["entry_source"],
        recipe_id=resolved["recipe_id"],
        date=entry_date,
        meal_type=entry_in.meal_type.value,
        food_id=resolved["food_id"],
        portion_id=resolved["portion_id"],
        food_name=resolved["food_name"],
        portion_unit=entry_in.portion_unit,
        portion_quantity=entry_in.portion_quantity,
        gram_weight_consumed=resolved["gram_weight_consumed"],
        calories=resolved["calories"],
        protein=resolved["protein"],
        carbs=resolved["carbs"],
        fat=resolved["fat"],
        fiber=resolved["fiber"],
        sugar=resolved["sugar"],
        sodium_mg=resolved["sodium_mg"],
        data_confidence=resolved["data_confidence"],
        extra_macros_json=json.dumps(entry_in.extra_macros) if entry_in.extra_macros is not None else None,
        logged_at=logged_naive,
        created_at=now_naive,
        updated_at=now_naive,
        deleted_at=None,
    )

    db.add(meal_entry)
    db.commit()
    db.refresh(meal_entry)

    return serialize_meal_entry(meal_entry)


@router.get(
    "/entries",
    response_model=List[MealEntryResponse],
    status_code=status.HTTP_200_OK,
    summary="List diary entries for the authenticated user by date",
)
def get_diary_entries(
    date: Optional[date] = Query(None, description="Target date (defaults to today UTC)"),
    meal_type: Optional[str] = Query(None, description="Optional meal type filter"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[MealEntryResponse]:
    """
    Retrieve active meal entries for the authenticated user on a given date.
    Strictly isolated: users can never read another user's diary entries.
    """
    target_date = date if isinstance(date, (dt.date, datetime)) else datetime.now(timezone.utc).date()
    if isinstance(target_date, datetime):
        target_date = target_date.date()

    stmt = (
        select(MealEntry)
        .where(
            MealEntry.user_id == current_user.id,
            MealEntry.date == target_date,
            MealEntry.deleted_at.is_(None),
        )
    )

    resolved_meal_type = (
        meal_type.value
        if isinstance(meal_type, MealType)
        else (meal_type.strip().lower() if isinstance(meal_type, str) else None)
    )
    if resolved_meal_type == "snacks":
        resolved_meal_type = "snack"
    if resolved_meal_type is not None:
        if resolved_meal_type not in CANONICAL_MEAL_TYPES:
            raise HTTPException(
                status_code=getattr(status, "HTTP_422_UNPROCESSABLE_CONTENT", 422),
                detail=f"Unsupported meal_type '{resolved_meal_type}'.",
            )
        stmt = stmt.where(MealEntry.meal_type == resolved_meal_type)

    stmt = stmt.order_by(MealEntry.logged_at.asc(), MealEntry.id.asc())
    return [serialize_meal_entry(r) for r in db.scalars(stmt).all()]


@router.get(
    "/history",
    response_model=List[MealEntryResponse],
    status_code=status.HTTP_200_OK,
    summary="List paginated historical diary entries across date ranges",
)
def get_diary_history(
    start_date: Optional[date] = Query(None),
    end_date: Optional[date] = Query(None),
    meal_type: Optional[str] = Query(None),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[MealEntryResponse]:
    stmt = select(MealEntry).where(
        MealEntry.user_id == current_user.id,
        MealEntry.deleted_at.is_(None),
    )
    if start_date:
        stmt = stmt.where(MealEntry.date >= start_date)
    if end_date:
        stmt = stmt.where(MealEntry.date <= end_date)
    if meal_type:
        norm = meal_type.strip().lower()
        if norm == "snacks":
            norm = "snack"
        stmt = stmt.where(MealEntry.meal_type == norm)
    stmt = stmt.order_by(MealEntry.date.desc(), MealEntry.logged_at.desc(), MealEntry.id.desc()).offset(offset).limit(limit)
    return [serialize_meal_entry(r) for r in db.scalars(stmt).all()]


@router.post(
    "/sync",
    response_model=SyncBatchResponse[MealEntryResponse],
    status_code=status.HTTP_200_OK,
    summary="Idempotent offline batch synchronization for food diary entries",
)
def sync_diary_entries(
    payload: MealEntrySyncRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SyncBatchResponse[MealEntryResponse]:
    def _create(item: MealEntrySyncItem, upd: datetime, del_at: Optional[datetime]) -> MealEntry:
        resolved = _compute_entry_fields(db=db, user_id=current_user.id, entry_in=item)
        entry_date = item.date or upd.date()
        return MealEntry(
            user_id=current_user.id,
            client_id=item.client_id.strip(),
            entry_source=resolved["entry_source"],
            recipe_id=resolved["recipe_id"],
            date=entry_date,
            meal_type=item.meal_type.value,
            food_id=resolved["food_id"],
            portion_id=resolved["portion_id"],
            food_name=resolved["food_name"],
            portion_unit=item.portion_unit,
            portion_quantity=item.portion_quantity,
            gram_weight_consumed=resolved["gram_weight_consumed"],
            calories=resolved["calories"],
            protein=resolved["protein"],
            carbs=resolved["carbs"],
            fat=resolved["fat"],
            fiber=resolved["fiber"],
            sugar=resolved["sugar"],
            sodium_mg=resolved["sodium_mg"],
            data_confidence=resolved["data_confidence"],
            extra_macros_json=json.dumps(item.extra_macros) if item.extra_macros is not None else None,
            logged_at=to_naive_utc(item.logged_at) or upd,
            created_at=upd,
            updated_at=upd,
            deleted_at=del_at,
        )

    def _update(
        row: MealEntry,
        item: MealEntrySyncItem,
        upd: datetime,
        del_at: Optional[datetime],
    ) -> None:
        if del_at is None or item.food_id is not None or item.food_name is not None:
            resolved = _compute_entry_fields(db=db, user_id=current_user.id, entry_in=item)
            row.entry_source = resolved["entry_source"]
            row.recipe_id = resolved["recipe_id"]
            row.food_id = resolved["food_id"]
            row.portion_id = resolved["portion_id"]
            row.food_name = resolved["food_name"]
            row.portion_unit = item.portion_unit
            row.portion_quantity = item.portion_quantity
            row.gram_weight_consumed = resolved["gram_weight_consumed"]
            row.calories = resolved["calories"]
            row.protein = resolved["protein"]
            row.carbs = resolved["carbs"]
            row.fat = resolved["fat"]
            row.fiber = resolved["fiber"]
            row.sugar = resolved["sugar"]
            row.sodium_mg = resolved["sodium_mg"]
            row.data_confidence = resolved["data_confidence"]
            if item.extra_macros is not None:
                row.extra_macros_json = json.dumps(item.extra_macros)
        row.meal_type = item.meal_type.value
        if item.date is not None:
            row.date = item.date
        if item.logged_at is not None:
            row.logged_at = to_naive_utc(item.logged_at) or row.logged_at
        row.updated_at = upd
        row.deleted_at = del_at

    return run_batch_sync(
        db=db,
        model=MealEntry,
        user_id=current_user.id,
        items=payload.items,
        create_fn=_create,
        update_fn=_update,
        serialize_fn=serialize_meal_entry,
    )


@router.get(
    "/changes",
    response_model=SyncPullResponse[MealEntryResponse],
    status_code=status.HTTP_200_OK,
    summary="Pull incremental food diary changes including tombstones",
)
def pull_diary_changes(
    since: Optional[datetime] = Query(None),
    include_deleted: bool = True,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SyncPullResponse[MealEntryResponse]:
    return run_incremental_pull(
        db=db,
        model=MealEntry,
        user_id=current_user.id,
        serialize_fn=serialize_meal_entry,
        since=since,
        include_deleted=include_deleted,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/summary",
    response_model=DailyDiarySummaryResponse,
    status_code=status.HTTP_200_OK,
    summary="Get aggregated daily nutritional summary and target progress",
)
def get_daily_summary(
    date: Optional[date] = Query(None, description="Target date (defaults to today UTC)"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DailyDiarySummaryResponse:
    """
    Retrieve aggregated daily nutrition for the authenticated user on a specified date.
    - Aggregates calories, protein, carbs, and fat.
    - Preserves nullable micronutrients without coercing to zero.
    - Reports known subtotals and completeness status.
    - Integrates user's profile estimated daily calorie target if available.
    - Groups entries into canonical meal sections: breakfast, lunch, dinner, snack.
    """
    target_date = date if isinstance(date, (dt.date, datetime)) else datetime.now(timezone.utc).date()
    if isinstance(target_date, datetime):
        target_date = target_date.date()

    entries = db.scalars(
        select(MealEntry)
        .where(
            MealEntry.user_id == current_user.id,
            MealEntry.date == target_date,
            MealEntry.deleted_at.is_(None),
        )
        .order_by(MealEntry.logged_at.asc(), MealEntry.id.asc())
    ).all()

    # Aggregate macros
    total_calories = round(sum(e.calories for e in entries), 2)
    total_protein = round(sum(e.protein for e in entries), 2)
    total_carbs = round(sum(e.carbs for e in entries), 2)
    total_fat = round(sum(e.fat for e in entries), 2)

    # Micronutrient completeness tracking
    fiber_vals = [e.fiber for e in entries]
    missing_fiber = sum(1 for v in fiber_vals if v is None)
    known_fiber = round(sum(v for v in fiber_vals if v is not None), 2)

    sugar_vals = [e.sugar for e in entries]
    missing_sugar = sum(1 for v in sugar_vals if v is None)
    known_sugar = round(sum(v for v in sugar_vals if v is not None), 2)

    sodium_vals = [e.sodium_mg for e in entries]
    missing_sodium = sum(1 for v in sodium_vals if v is None)
    known_sodium = round(sum(v for v in sodium_vals if v is not None), 2)

    # Resolve profile targets if user has completed onboarding profile
    profile = db.scalar(
        select(UserProfile).where(UserProfile.user_id == current_user.id)
    )

    target_cals: Optional[int] = None
    remaining_cals: Optional[float] = None
    protein_target: Optional[float] = None
    carbs_target: Optional[float] = None
    fat_target: Optional[float] = None

    if profile is not None and profile.onboarding_completed:
        target_cals = estimate_daily_calories(
            age=profile.age,
            height_cm=profile.height_cm,
            weight_kg=profile.weight_kg,
            gender=profile.gender,
            activity_level=profile.activity_level,
            fitness_goal=profile.fitness_goal,
        )
        remaining_cals = max(0.0, round(target_cals - total_calories, 2))
        protein_target = round(target_cals * 0.25 / 4.0, 1)
        carbs_target = round(target_cals * 0.50 / 4.0, 1)
        fat_target = round(target_cals * 0.25 / 9.0, 1)

    # Group entries by canonical meal sections
    meal_sections: Dict[str, MealSectionSummary] = {}
    for mtype in CANONICAL_MEAL_TYPES:
        meal_items = [e for e in entries if e.meal_type == mtype]
        meal_sections[mtype] = MealSectionSummary(
            meal_type=mtype,
            total_calories=round(sum(i.calories for i in meal_items), 2),
            total_protein=round(sum(i.protein for i in meal_items), 2),
            total_carbs=round(sum(i.carbs for i in meal_items), 2),
            total_fat=round(sum(i.fat for i in meal_items), 2),
            items=meal_items,
        )

    return DailyDiarySummaryResponse(
        date=target_date,
        target_calories=target_cals,
        calories=DailyCalorieSummary(
            consumed=total_calories,
            target=target_cals,
            remaining=remaining_cals,
            unit="kcal",
        ),
        macros={
            "protein": DailyNutrientSummary(consumed=total_protein, target=protein_target, unit="g"),
            "carbs": DailyNutrientSummary(consumed=total_carbs, target=carbs_target, unit="g"),
            "fat": DailyNutrientSummary(consumed=total_fat, target=fat_target, unit="g"),
        },
        micronutrients={
            "fiber": MicronutrientSummaryItem(
                known_subtotal=known_fiber,
                is_complete=(missing_fiber == 0),
                missing_count=missing_fiber,
                unit="g",
            ),
            "sugar": MicronutrientSummaryItem(
                known_subtotal=known_sugar,
                is_complete=(missing_sugar == 0),
                missing_count=missing_sugar,
                unit="g",
            ),
            "sodium_mg": MicronutrientSummaryItem(
                known_subtotal=known_sodium,
                is_complete=(missing_sodium == 0),
                missing_count=missing_sodium,
                unit="mg",
            ),
        },
        meals=meal_sections,
        total_entries=len(entries),
    )


@router.patch(
    "/entries/{entry_id}",
    response_model=MealEntryResponse,
    status_code=status.HTTP_200_OK,
    summary="Update a meal entry's portion, quantity, meal type, or date",
)
def update_diary_entry(
    entry_id: int,
    update_in: MealEntryUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MealEntryResponse:
    """
    Update an existing meal entry for the authenticated user.
    - Recalculates nutrition snapshot if quantity or portion unit changed.
    - Returns 404 if the entry does not exist or belongs to another user (anti-enumeration).
    """
    entry = db.scalar(
        select(MealEntry)
        .where(
            MealEntry.id == entry_id,
            MealEntry.user_id == current_user.id,
            MealEntry.deleted_at.is_(None),
        )
    )

    if entry is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Meal entry with ID {entry_id} not found.",
        )

    if entry.food_id is None:
        if update_in.food_name is not None:
            entry.food_name = update_in.food_name.strip()
        if update_in.portion_unit is not None:
            entry.portion_unit = update_in.portion_unit
        if update_in.portion_quantity is not None:
            entry.portion_quantity = update_in.portion_quantity
        if update_in.gram_weight_consumed is not None:
            entry.gram_weight_consumed = update_in.gram_weight_consumed
        if update_in.calories is not None:
            entry.calories = update_in.calories
        if update_in.protein is not None:
            entry.protein = update_in.protein
        if update_in.carbs is not None:
            entry.carbs = update_in.carbs
        if update_in.fat is not None:
            entry.fat = update_in.fat
        if update_in.fiber is not None:
            entry.fiber = update_in.fiber
        if update_in.sugar is not None:
            entry.sugar = update_in.sugar
        if update_in.sodium_mg is not None:
            entry.sodium_mg = update_in.sodium_mg
        if update_in.extra_macros is not None:
            entry.extra_macros_json = json.dumps(update_in.extra_macros)
    else:
        quantity_changed = (
            update_in.portion_quantity is not None
            and update_in.portion_quantity != entry.portion_quantity
        )
        unit_changed = (
            update_in.portion_unit is not None
            and update_in.portion_unit != entry.portion_unit
        )
        prep_changed = update_in.preparation_state is not None

        if quantity_changed or unit_changed or prep_changed:
            food = db.scalar(
                select(Food)
                .options(selectinload(Food.portions))
                .where(Food.id == entry.food_id)
            )
            if food is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Associated catalog food record no longer exists.",
                )

            new_quantity = (
                update_in.portion_quantity
                if update_in.portion_quantity is not None
                else entry.portion_quantity
            )
            new_unit = (
                update_in.portion_unit
                if update_in.portion_unit is not None
                else entry.portion_unit
            )
            new_prep = update_in.preparation_state or "raw"

            try:
                breakdown = calculate_ingredient_nutrition(
                    food=food,
                    quantity=new_quantity,
                    unit=new_unit,
                    preparation_state=new_prep,
                )
            except ValueError as err:
                raise HTTPException(
                    status_code=getattr(status, "HTTP_422_UNPROCESSABLE_CONTENT", 422),
                    detail=str(err),
                )

            entry.portion_quantity = new_quantity
            entry.portion_unit = new_unit
            entry.portion_id = _resolve_matched_portion_id(food, new_unit)
            entry.gram_weight_consumed = breakdown.gram_weight
            entry.calories = breakdown.calories
            entry.protein = breakdown.protein
            entry.carbs = breakdown.carbs
            entry.fat = breakdown.fat
            entry.fiber = breakdown.fiber
            entry.sugar = breakdown.sugar
            entry.sodium_mg = breakdown.sodium_mg

    if update_in.meal_type is not None:
        entry.meal_type = update_in.meal_type.value

    if update_in.date is not None:
        entry.date = update_in.date

    entry.updated_at = utc_now_naive()
    db.commit()
    db.refresh(entry)

    return serialize_meal_entry(entry)


@router.delete(
    "/entries/{entry_id}",
    status_code=status.HTTP_200_OK,
    summary="Delete a meal entry for the authenticated user",
)
def delete_diary_entry(
    entry_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """
    Soft-delete a meal entry strictly scoped to the authenticated user using a tombstone.
    Returns 404 if the entry does not exist, is already deleted, or belongs to another user.
    """
    entry = db.scalar(
        select(MealEntry)
        .where(
            MealEntry.id == entry_id,
            MealEntry.user_id == current_user.id,
            MealEntry.deleted_at.is_(None),
        )
    )

    if entry is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Meal entry with ID {entry_id} not found.",
        )

    now_naive = utc_now_naive()
    entry.deleted_at = now_naive
    entry.updated_at = now_naive
    db.commit()

    return {
        "success": True,
        "message": f"Meal entry with ID {entry_id} deleted successfully.",
        "client_id": entry.client_id,
    }
