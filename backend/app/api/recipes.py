from datetime import datetime, timezone
import json
from typing import List, Optional
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.core.config import settings
from app.core.rate_limit import limiter
from app.db.session import get_db
from app.models.saved_recipe import SavedRecipe
from app.models.user import User
from app.schemas.recipe_generator import (
    RecipeGenerationRequest,
    RecipeGenerationResponse,
)
from app.schemas.saved_recipe import (
    SavedRecipeCreate,
    SavedRecipeItem,
    SavedRecipeSyncItem,
    SavedRecipeSyncRequest,
)
from app.schemas.sync import SyncBatchResponse, SyncPullResponse
from app.services.sync_engine import (
    run_batch_sync,
    run_incremental_pull,
    to_aware_utc,
    utc_now_naive,
)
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

router = APIRouter()


@router.post(
    "/generate",
    response_model=RecipeGenerationResponse,
    status_code=status.HTTP_200_OK,
    summary="Generate recipe dynamically using AI and validate with Checkpoint C engines",
)
async def generate_recipe(
    recipe_request: RecipeGenerationRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RecipeGenerationResponse:
    """
    Generate a personalized recipe on-demand based on available ingredients and user profile.
    
    Guarantees:
    1. Authenticated: Requires valid JWT bearer token.
    2. Rate limited: Enforces per-user sliding window limits (default 5 requests/min).
    3. Anonymized: Zero PII sent to AI provider.
    4. Dual-phase validated: Verified through Checkpoint C nutrition calculation & allergy safety engines.
    """
    # 1. Enforce per-user rate limiting
    if settings.rate_limit_enabled:
        user_key = f"recipe_gen:user:{current_user.id}"
        allowed, retry_after = limiter.check_rate_limit(
            key=user_key,
            max_requests=settings.rate_limit_recipe_requests,
            window_seconds=settings.rate_limit_recipe_window_seconds,
        )
        if not allowed:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Recipe generation rate limit exceeded. Please retry after {retry_after} seconds.",
                headers={"Retry-After": str(retry_after)},
            )

    # 2. Extract user profile constraints safely
    profile = current_user.profile if current_user.profile and current_user.profile.onboarding_completed else None

    # 3. Construct anonymized prompt
    prompt, system_instruction = build_anonymized_prompt(recipe_request, profile)

    # 4. Instantiate configured provider and request structured recipe
    try:
        provider = get_ai_provider()
        raw_recipe, metadata = await provider.generate_structured_recipe(
            prompt=prompt,
            system_instruction=system_instruction,
        )
    except AIConfigurationError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except AIQuotaExceededError as exc:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=str(exc),
        ) from exc
    except AITimeoutError as exc:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail=str(exc),
        ) from exc
    except AIResponseParseError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc
    except AIProviderUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    # 5. Dual-Phase Deterministic Validation via Checkpoint C
    validated_response = validate_and_enrich_recipe(
        raw_recipe=raw_recipe,
        user_profile=profile,
        db=db,
        ai_metadata=metadata,
    )

    return validated_response


def _to_saved_recipe_item(row: SavedRecipe) -> SavedRecipeItem:
    return SavedRecipeItem(
        id=row.id,
        user_id=row.user_id,
        client_id=row.client_id,
        title=row.title,
        description=row.description,
        servings=row.servings,
        prep_time_minutes=row.prep_time_minutes,
        cook_time_minutes=row.cook_time_minutes,
        cuisine=row.cuisine,
        ingredients=json.loads(row.ingredients_json or "[]"),
        instructions=json.loads(row.instructions_json or "[]"),
        nutrition=json.loads(row.nutrition_json or "{}"),
        safety=json.loads(row.safety_json or "{}"),
        nutrition_explanation=row.nutrition_explanation,
        estimated_cost_inr=row.estimated_cost_inr,
        created_at=to_aware_utc(row.created_at) or datetime.now(timezone.utc),
        updated_at=to_aware_utc(row.updated_at or row.created_at) or datetime.now(timezone.utc),
        deleted_at=to_aware_utc(row.deleted_at),
    )


@router.get(
    "/saved",
    response_model=List[SavedRecipeItem],
    status_code=status.HTTP_200_OK,
    summary="List saved recipes for authenticated user",
)
def list_saved_recipes(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[SavedRecipeItem]:
    rows = db.scalars(
        select(SavedRecipe)
        .where(
            SavedRecipe.user_id == current_user.id,
            SavedRecipe.deleted_at.is_(None),
        )
        .order_by(SavedRecipe.created_at.desc())
    ).all()
    return [_to_saved_recipe_item(r) for r in rows]


@router.post(
    "/saved",
    response_model=SavedRecipeItem,
    status_code=status.HTTP_201_CREATED,
    summary="Save a generated recipe to user cookbook",
)
def save_recipe(
    payload: SavedRecipeCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SavedRecipeItem:
    cid = (payload.client_id or str(uuid.uuid4())).strip()
    existing = db.scalar(
        select(SavedRecipe).where(
            SavedRecipe.user_id == current_user.id,
            SavedRecipe.client_id == cid,
        )
    )
    if existing is not None:
        return _to_saved_recipe_item(existing)

    now_naive = utc_now_naive()
    record = SavedRecipe(
        user_id=current_user.id,
        client_id=cid,
        title=payload.title.strip(),
        description=payload.description,
        servings=payload.servings,
        prep_time_minutes=payload.prep_time_minutes,
        cook_time_minutes=payload.cook_time_minutes,
        cuisine=payload.cuisine,
        ingredients_json=json.dumps(payload.ingredients),
        instructions_json=json.dumps(payload.instructions),
        nutrition_json=json.dumps(payload.nutrition),
        safety_json=json.dumps(payload.safety),
        nutrition_explanation=payload.nutrition_explanation,
        estimated_cost_inr=payload.estimated_cost_inr,
        created_at=now_naive,
        updated_at=now_naive,
        deleted_at=None,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return _to_saved_recipe_item(record)


@router.delete(
    "/saved/{recipe_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a saved recipe belonging to the authenticated user",
)
def delete_saved_recipe(
    recipe_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    record = db.scalar(
        select(SavedRecipe).where(
            SavedRecipe.id == recipe_id,
            SavedRecipe.user_id == current_user.id,
            SavedRecipe.deleted_at.is_(None),
        )
    )
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Saved recipe {recipe_id} not found.",
        )
    now_naive = utc_now_naive()
    record.deleted_at = now_naive
    record.updated_at = now_naive
    db.commit()


@router.post(
    "/saved/sync",
    response_model=SyncBatchResponse[SavedRecipeItem],
    status_code=status.HTTP_200_OK,
    summary="Idempotent offline batch synchronization for saved recipes",
)
def sync_saved_recipes(
    payload: SavedRecipeSyncRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SyncBatchResponse[SavedRecipeItem]:
    def _create(
        item: SavedRecipeSyncItem,
        upd: datetime,
        del_at: Optional[datetime],
    ) -> SavedRecipe:
        return SavedRecipe(
            user_id=current_user.id,
            client_id=item.client_id.strip(),
            title=item.title.strip(),
            description=item.description,
            servings=item.servings,
            prep_time_minutes=item.prep_time_minutes,
            cook_time_minutes=item.cook_time_minutes,
            cuisine=item.cuisine,
            ingredients_json=json.dumps(item.ingredients),
            instructions_json=json.dumps(item.instructions),
            nutrition_json=json.dumps(item.nutrition),
            safety_json=json.dumps(item.safety),
            nutrition_explanation=item.nutrition_explanation,
            estimated_cost_inr=item.estimated_cost_inr,
            created_at=upd,
            updated_at=upd,
            deleted_at=del_at,
        )

    def _update(
        row: SavedRecipe,
        item: SavedRecipeSyncItem,
        upd: datetime,
        del_at: Optional[datetime],
    ) -> None:
        row.title = item.title.strip()
        row.description = item.description
        row.servings = item.servings
        row.prep_time_minutes = item.prep_time_minutes
        row.cook_time_minutes = item.cook_time_minutes
        row.cuisine = item.cuisine
        row.ingredients_json = json.dumps(item.ingredients)
        row.instructions_json = json.dumps(item.instructions)
        row.nutrition_json = json.dumps(item.nutrition)
        row.safety_json = json.dumps(item.safety)
        row.nutrition_explanation = item.nutrition_explanation
        row.estimated_cost_inr = item.estimated_cost_inr
        row.updated_at = upd
        row.deleted_at = del_at

    return run_batch_sync(
        db=db,
        model=SavedRecipe,
        user_id=current_user.id,
        items=payload.items,
        create_fn=_create,
        update_fn=_update,
        serialize_fn=_to_saved_recipe_item,
    )


@router.get(
    "/saved/changes",
    response_model=SyncPullResponse[SavedRecipeItem],
    status_code=status.HTTP_200_OK,
    summary="Pull incremental saved recipe changes including tombstones",
)
def pull_saved_recipe_changes(
    since: Optional[datetime] = Query(None),
    include_deleted: bool = True,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SyncPullResponse[SavedRecipeItem]:
    return run_incremental_pull(
        db=db,
        model=SavedRecipe,
        user_id=current_user.id,
        serialize_fn=_to_saved_recipe_item,
        since=since,
        include_deleted=include_deleted,
        limit=limit,
        offset=offset,
    )
