from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.core.config import settings
from app.core.rate_limit import limiter
from app.db.session import get_db
from app.models.user import User
from app.schemas.recipe_generator import (
    RecipeGenerationRequest,
    RecipeGenerationResponse,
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
