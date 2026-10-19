from typing import List
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.db.session import get_db
from app.models.food import Food
from app.schemas.food import FoodDetailResponse, FoodSearchItem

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
        .order_by(Food.name.asc())
        .limit(limit)
    )

    results = db.scalars(stmt).all()
    return results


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
