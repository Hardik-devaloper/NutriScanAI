from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.api.dependencies import get_current_user
from app.db.session import get_db
from app.models.food import Food, FoodPortion
from app.models.user import User
from app.schemas.food import CustomFoodCreate, FoodDetailResponse, FoodSearchItem

router = APIRouter(
    prefix="/api/v1/foods",
    tags=["foods"],
)


@router.get(
    "/search",
    response_model=List[FoodSearchItem],
    status_code=status.HTTP_200_OK,
    summary="Search food catalog by name, regional name, or category",
)
def search_foods(
    q: str = Query(..., min_length=1, max_length=100, description="Search query string"),
    category: Optional[str] = Query(None, max_length=100, description="Optional category filter"),
    dietary_type: Optional[str] = Query(None, max_length=50, description="Optional dietary filter"),
    limit: int = Query(20, ge=1, le=100, description="Maximum number of results (1-100)"),
    db: Session = Depends(get_db),
) -> List[FoodSearchItem]:
    """
    Search verified foods case-insensitively across name, regional name, and category.
    Returns foods with all calibrated kitchen portions and nutrient metadata.
    Never fabricates foods, portions, or nutrition values.
    """
    cleaned_query = q.strip()
    if not cleaned_query:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Search query cannot be empty or solely whitespace.",
        )

    norm_term = cleaned_query.lower()

    stmt = (
        select(Food)
        .options(selectinload(Food.portions))
        .where(
            or_(
                func.lower(Food.name).contains(norm_term),
                func.lower(Food.regional_name).contains(norm_term),
                func.lower(Food.category).contains(norm_term),
            )
        )
    )
    if isinstance(category, str) and category.strip():
        stmt = stmt.where(func.lower(Food.category).contains(category.strip().lower()))
    if isinstance(dietary_type, str) and dietary_type.strip():
        stmt = stmt.where(func.lower(Food.dietary_type) == dietary_type.strip().lower())

    stmt = stmt.order_by(Food.name.asc()).limit(limit)

    results = db.scalars(stmt).all()
    return results


@router.get(
    "/custom",
    response_model=List[FoodSearchItem],
    status_code=status.HTTP_200_OK,
    summary="List authenticated user's custom foods",
)
def list_custom_foods(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[FoodSearchItem]:
    stmt = (
        select(Food)
        .options(selectinload(Food.portions))
        .where(Food.created_by_user_id == current_user.id)
        .order_by(Food.created_at.desc())
    )
    return list(db.scalars(stmt).all())


@router.post(
    "/custom",
    response_model=FoodDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a custom food entry scoped to the authenticated user",
)
def create_custom_food(
    payload: CustomFoodCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FoodDetailResponse:
    new_food = Food(
        name=payload.name.strip(),
        regional_name=payload.regional_name.strip() if payload.regional_name else None,
        category=payload.category.strip(),
        dietary_type=payload.dietary_type.strip().lower(),
        data_source="USER_CUSTOM",
        source_attribution=f"User custom food (#{current_user.id})",
        preparation_type="cooked_recipe",
        data_confidence="estimated",
        serving_basis="100g",
        calories_per_100g=payload.calories_per_100g,
        protein_per_100g=payload.protein_per_100g,
        carbs_per_100g=payload.carbs_per_100g,
        fat_per_100g=payload.fat_per_100g,
        fiber_per_100g=payload.fiber_per_100g,
        sugar_per_100g=payload.sugar_per_100g,
        sodium_mg_per_100g=payload.sodium_mg_per_100g,
        created_by_user_id=current_user.id,
    )
    db.add(new_food)
    db.flush()

    portion = FoodPortion(
        food_id=new_food.id,
        unit_name=payload.serving_unit_name.strip(),
        gram_weight=payload.serving_gram_weight,
        description=payload.serving_description
        or f"1 {payload.serving_unit_name.strip()} ({round(payload.serving_gram_weight)}g)",
        is_default=True,
    )
    db.add(portion)
    db.commit()
    db.refresh(new_food)
    loaded = db.scalar(
        select(Food).options(selectinload(Food.portions)).where(Food.id == new_food.id)
    )
    return loaded


@router.get(
    "/{food_id}",
    response_model=FoodDetailResponse,
    status_code=status.HTTP_200_OK,
    summary="Get food details by ID with calibrated portions",
)
def get_food_detail(
    food_id: int,
    db: Session = Depends(get_db),
) -> FoodDetailResponse:
    """
    Retrieve full nutrient profile and calibrated portion options for a specific catalog food.
    Returns 404 if the food does not exist.
    """
    food = db.scalar(
        select(Food)
        .options(selectinload(Food.portions))
        .where(Food.id == food_id)
    )

    if food is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Food with ID {food_id} not found in catalog.",
        )

    return food
