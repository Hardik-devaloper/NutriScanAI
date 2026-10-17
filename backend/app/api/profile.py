from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.db.session import get_db
from app.models.profile import UserProfile
from app.models.user import User
from app.schemas.profile import (
    ProfileCreateRequest,
    ProfileReplaceRequest,
    ProfileResponse,
    ProfileUpdateRequest,
    calculate_bmi,
    estimate_daily_calories,
)

router = APIRouter(
    prefix="/api/v1/profile",
    tags=["profile"],
)


def _build_profile_response(profile: UserProfile) -> ProfileResponse:
    bmi_val = calculate_bmi(profile.height_cm, profile.weight_kg)
    estimated_cals = estimate_daily_calories(
        age=profile.age,
        height_cm=profile.height_cm,
        weight_kg=profile.weight_kg,
        gender=profile.gender,
        activity_level=profile.activity_level,
        fitness_goal=profile.fitness_goal,
    )
    return ProfileResponse(
        id=profile.id,
        user_id=profile.user_id,
        age=profile.age,
        height_cm=profile.height_cm,
        weight_kg=profile.weight_kg,
        gender=profile.gender,
        dietary_preference=profile.dietary_preference,
        activity_level=profile.activity_level,
        fitness_goal=profile.fitness_goal,
        allergies=profile.allergies or [],
        health_conditions=profile.health_conditions or [],
        health_data_consent=profile.health_data_consent,
        health_data_consent_at=profile.health_data_consent_at,
        onboarding_completed=profile.onboarding_completed,
        bmi=bmi_val,
        estimated_daily_calories=estimated_cals,
        created_at=profile.created_at,
        updated_at=profile.updated_at,
    )


@router.get("/me", response_model=ProfileResponse)
def get_my_profile(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProfileResponse:
    """Retrieve the current authenticated user's profile."""
    profile = db.scalar(
        select(UserProfile).where(UserProfile.user_id == current_user.id)
    )

    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Profile not found.",
        )

    return _build_profile_response(profile)


@router.post(
    "/me",
    response_model=ProfileResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_my_profile(
    request: ProfileCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProfileResponse:
    """Create a new profile for the current authenticated user."""
    existing_profile = db.scalar(
        select(UserProfile).where(UserProfile.user_id == current_user.id)
    )

    if existing_profile is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Profile already exists for this account. Use PATCH or PUT to update.",
        )

    now = datetime.now(timezone.utc)
    consent_at: Optional[datetime] = now if request.health_data_consent else None

    # Handle health data consent policy: clear health data if consent is false
    final_allergies = request.allergies if request.health_data_consent else []
    final_conditions = request.health_conditions if request.health_data_consent else []

    profile = UserProfile(
        user_id=current_user.id,
        age=request.age,
        height_cm=request.height_cm,
        weight_kg=request.weight_kg,
        gender=request.gender.value if request.gender else None,
        dietary_preference=request.dietary_preference.value,
        activity_level=request.activity_level.value,
        fitness_goal=request.fitness_goal.value,
        allergies=final_allergies,
        health_conditions=final_conditions,
        health_data_consent=request.health_data_consent,
        health_data_consent_at=consent_at,
        onboarding_completed=True,  # Successfully validated and saved
        created_at=now,
        updated_at=now,
    )

    db.add(profile)
    db.commit()
    db.refresh(profile)

    return _build_profile_response(profile)


@router.patch("/me", response_model=ProfileResponse)
def patch_my_profile(
    request: ProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProfileResponse:
    """
    Partial update of the current user's profile.
    If health_data_consent is set to False (withdrawn), optional health data
    (allergies, health conditions) is immediately erased and consent timestamp cleared.
    """
    profile = db.scalar(
        select(UserProfile).where(UserProfile.user_id == current_user.id)
    )

    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Profile not found. Please complete onboarding first.",
        )

    now = datetime.now(timezone.utc)

    if request.age is not None:
        profile.age = request.age
    if request.height_cm is not None:
        profile.height_cm = request.height_cm
    if request.weight_kg is not None:
        profile.weight_kg = request.weight_kg
    if request.gender is not None:
        profile.gender = request.gender.value
    if request.dietary_preference is not None:
        profile.dietary_preference = request.dietary_preference.value
    if request.activity_level is not None:
        profile.activity_level = request.activity_level.value
    if request.fitness_goal is not None:
        profile.fitness_goal = request.fitness_goal.value

    # Consent withdrawal or update logic
    if request.health_data_consent is False:
        # User explicitly revoked consent: purge sensitive optional health data
        profile.health_data_consent = False
        profile.health_data_consent_at = None
        profile.allergies = []
        profile.health_conditions = []
    elif request.health_data_consent is True:
        # Consent granted / renewed
        if not profile.health_data_consent:
            profile.health_data_consent_at = now
        profile.health_data_consent = True

        if request.allergies is not None:
            profile.allergies = request.allergies
        if request.health_conditions is not None:
            profile.health_conditions = request.health_conditions
    else:
        # health_data_consent was not provided in the patch payload
        if (
            request.allergies is not None and len(request.allergies) > 0
        ) or (
            request.health_conditions is not None and len(request.health_conditions) > 0
        ):
            if not profile.health_data_consent:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Explicit consent is required to store allergy or health condition data.",
                )
            if request.allergies is not None:
                profile.allergies = request.allergies
            if request.health_conditions is not None:
                profile.health_conditions = request.health_conditions
        else:
            if request.allergies is not None:
                profile.allergies = request.allergies
            if request.health_conditions is not None:
                profile.health_conditions = request.health_conditions

    profile.updated_at = now
    db.commit()
    db.refresh(profile)

    return _build_profile_response(profile)


@router.put("/me", response_model=ProfileResponse)
def put_my_profile(
    request: ProfileReplaceRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProfileResponse:
    """
    Full replacement of the current user's profile.
    Replaces all fields with the provided payload.
    """
    profile = db.scalar(
        select(UserProfile).where(UserProfile.user_id == current_user.id)
    )

    now = datetime.now(timezone.utc)
    consent_at: Optional[datetime] = now if request.health_data_consent else None

    final_allergies = request.allergies if request.health_data_consent else []
    final_conditions = request.health_conditions if request.health_data_consent else []

    if profile is None:
        profile = UserProfile(
            user_id=current_user.id,
            age=request.age,
            height_cm=request.height_cm,
            weight_kg=request.weight_kg,
            gender=request.gender.value if request.gender else None,
            dietary_preference=request.dietary_preference.value,
            activity_level=request.activity_level.value,
            fitness_goal=request.fitness_goal.value,
            allergies=final_allergies,
            health_conditions=final_conditions,
            health_data_consent=request.health_data_consent,
            health_data_consent_at=consent_at,
            onboarding_completed=True,
            created_at=now,
            updated_at=now,
        )
        db.add(profile)
    else:
        profile.age = request.age
        profile.height_cm = request.height_cm
        profile.weight_kg = request.weight_kg
        profile.gender = request.gender.value if request.gender else None
        profile.dietary_preference = request.dietary_preference.value
        profile.activity_level = request.activity_level.value
        profile.fitness_goal = request.fitness_goal.value
        profile.allergies = final_allergies
        profile.health_conditions = final_conditions
        profile.health_data_consent = request.health_data_consent
        profile.health_data_consent_at = consent_at
        profile.onboarding_completed = True
        profile.updated_at = now

    db.commit()
    db.refresh(profile)

    return _build_profile_response(profile)
