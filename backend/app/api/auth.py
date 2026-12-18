from datetime import datetime, timedelta, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import delete as sql_delete, select
from sqlalchemy.orm import Session

from app.api.dependencies import get_auth_context, get_current_user
from app.core.config import settings
from app.core.rate_limit import limiter, rate_limit
from app.core.security import (
    create_access_token,
    ensure_utc,
    generate_opaque_token,
    hash_opaque_token,
    hash_password,
    normalize_email,
    verify_password,
    verify_password_or_dummy,
)
from app.db.session import get_db
from app.models.auth_session import AuthActionToken, UserSession
from app.models.body_metrics import BodyweightLog, BodyMeasurement, CustomMeasurementDef
from app.models.food import Food, MealEntry
from app.models.kitchen import GroceryItem, PantryItem, UserKitchenSettings
from app.models.planning import MealPlan, UserProgressRecord
from app.models.profile import UserProfile
from app.models.saved_recipe import SavedRecipe
from app.models.user import User
from app.models.water import WaterLog
from app.models.workout import (
    CustomExercise,
    PersonalRecord,
    WorkoutExercise,
    WorkoutRoutine,
    WorkoutSession,
    WorkoutSet,
)
from app.schemas.auth import (
    ChangePasswordRequest,
    DeleteAccountRequest,
    EmailVerificationConfirmRequest,
    LogoutRequest,
    MessageResponse,
    PasswordResetConfirmRequest,
    PasswordResetRequest,
    RefreshTokenRequest,
    SessionInfoResponse,
    TokenResponse,
    UserLoginRequest,
    UserRegisterRequest,
    UserResponse,
)
from app.services.email_service import (
    EmailDeliveryNotConfiguredError,
    is_email_delivery_configured,
    send_transactional_email,
)


router = APIRouter(
    prefix="/api/v1/auth",
    tags=["Authentication"],
)

_optional_bearer = HTTPBearer(auto_error=False)


def _extract_client_metadata(http_request: Optional[Request]) -> tuple[Optional[str], Optional[str]]:
    if http_request is None:
        return None, None
    ua = http_request.headers.get("user-agent")
    clean_ua = ua[:255] if ua else None
    client_ip = limiter.get_client_ip(http_request)[:64]
    return clean_ua, client_ip


def _issue_session_tokens(
    *,
    user: User,
    db: Session,
    device_name: Optional[str] = None,
    device_platform: Optional[str] = None,
    http_request: Optional[Request] = None,
) -> TokenResponse:
    now = datetime.now(timezone.utc)
    refresh_token = generate_opaque_token(48)
    refresh_hash = hash_opaque_token(refresh_token)
    user_agent, ip_address = _extract_client_metadata(http_request)

    session = UserSession(
        user_id=user.id,
        token_hash=refresh_hash,
        device_name=device_name.strip()[:120] if device_name else None,
        device_platform=device_platform.strip()[:40] if device_platform else None,
        user_agent=user_agent,
        ip_address=ip_address,
        created_at=now,
        last_used_at=now,
        expires_at=now + timedelta(days=settings.refresh_token_expire_days),
    )
    db.add(session)
    db.commit()
    db.refresh(session)

    access_token = create_access_token(
        subject=str(user.id),
        session_id=session.id,
        token_version=user.token_version,
    )

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        token_type="bearer",
        expires_in=settings.access_token_expire_minutes * 60,
        session_id=session.id,
    )


def _revoke_user_sessions(
    *,
    db: Session,
    user_id: int,
    reason: str,
    exclude_session_id: Optional[str] = None,
) -> int:
    now = datetime.now(timezone.utc)
    stmt = select(UserSession).where(
        UserSession.user_id == user_id,
        UserSession.revoked_at.is_(None),
    )
    if exclude_session_id is not None:
        stmt = stmt.where(UserSession.id != exclude_session_id)
    sessions = db.scalars(stmt).all()
    for sess in sessions:
        sess.revoked_at = now
        sess.revocation_reason = reason
    return len(sessions)


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(rate_limit(scope="register"))],
)
def register(
    request: UserRegisterRequest,
    db: Session = Depends(get_db),
):
    normalized_email = normalize_email(request.email)

    existing_user = db.scalar(
        select(User).where(User.email == normalized_email)
    )

    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user with this email already exists.",
        )

    user = User(
        email=normalized_email,
        password_hash=hash_password(request.password),
        full_name=request.full_name.strip(),
    )

    db.add(user)
    db.commit()
    db.refresh(user)

    return user


@router.post(
    "/login",
    response_model=TokenResponse,
    dependencies=[Depends(rate_limit(scope="login"))],
)
def login(
    request: UserLoginRequest,
    db: Session = Depends(get_db),
    http_request: Request = None,  # type: ignore[assignment]
):
    normalized_email = normalize_email(request.email)

    user = db.scalar(
        select(User).where(User.email == normalized_email)
    )

    target_hash = user.password_hash if user else None
    password_valid = verify_password_or_dummy(request.password, target_hash)

    if not user or not password_valid:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is inactive.",
        )

    return _issue_session_tokens(
        user=user,
        db=db,
        device_name=request.device_name,
        device_platform=request.device_platform,
        http_request=http_request,
    )


@router.post(
    "/refresh",
    response_model=TokenResponse,
    dependencies=[Depends(rate_limit(max_requests=20, window_seconds=60, scope="refresh"))],
)
def refresh_tokens(
    request: RefreshTokenRequest,
    db: Session = Depends(get_db),
    http_request: Request = None,  # type: ignore[assignment]
):
    incoming_hash = hash_opaque_token(request.refresh_token)
    now = datetime.now(timezone.utc)

    session = db.scalar(
        select(UserSession).where(UserSession.token_hash == incoming_hash)
    )

    if session is None:
        reused_session = db.scalar(
            select(UserSession).where(UserSession.previous_token_hash == incoming_hash)
        )
        if reused_session is not None:
            user = db.scalar(select(User).where(User.id == reused_session.user_id))
            _revoke_user_sessions(
                db=db,
                user_id=reused_session.user_id,
                reason="refresh_token_reuse_detected",
            )
            if user is not None:
                user.token_version += 1
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Refresh token reuse detected. All sessions revoked.",
                headers={"WWW-Authenticate": "Bearer"},
            )

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if session.revoked_at is not None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session has been revoked.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if ensure_utc(session.expires_at) <= now:
        session.revoked_at = now
        session.revocation_reason = "refresh_token_expired"
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token has expired.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user = db.scalar(select(User).where(User.id == session.user_id))
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is inactive.",
        )

    new_refresh_token = generate_opaque_token(48)
    new_hash = hash_opaque_token(new_refresh_token)
    user_agent, ip_address = _extract_client_metadata(http_request)

    session.previous_token_hash = incoming_hash
    session.token_hash = new_hash
    session.last_used_at = now
    session.expires_at = now + timedelta(days=settings.refresh_token_expire_days)
    if user_agent:
        session.user_agent = user_agent
    if ip_address:
        session.ip_address = ip_address
    db.commit()

    access_token = create_access_token(
        subject=str(user.id),
        session_id=session.id,
        token_version=user.token_version,
    )

    return TokenResponse(
        access_token=access_token,
        refresh_token=new_refresh_token,
        token_type="bearer",
        expires_in=settings.access_token_expire_minutes * 60,
        session_id=session.id,
    )


@router.post(
    "/logout",
    response_model=MessageResponse,
)
def logout(
    request: Optional[LogoutRequest] = None,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(_optional_bearer),
    db: Session = Depends(get_db),
):
    now = datetime.now(timezone.utc)
    auth_user: Optional[User] = None
    auth_sid: Optional[str] = None

    if credentials is not None:
        auth_user, auth_sid = get_auth_context(credentials=credentials, db=db)

    body = request or LogoutRequest()
    if auth_user is None and not body.refresh_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials or refresh_token required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if body.all_devices:
        if auth_user is None and body.refresh_token:
            rt_hash = hash_opaque_token(body.refresh_token)
            sess = db.scalar(select(UserSession).where(UserSession.token_hash == rt_hash))
            if sess is None:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid refresh token.",
                )
            auth_user = db.scalar(select(User).where(User.id == sess.user_id))
        if auth_user is not None:
            _revoke_user_sessions(db=db, user_id=auth_user.id, reason="logout_all_devices")
            auth_user.token_version += 1
            db.commit()
        return MessageResponse(message="Logged out from all devices.")

    revoked_any = False
    if auth_sid is not None and auth_user is not None:
        sess = db.scalar(
            select(UserSession).where(
                UserSession.id == auth_sid,
                UserSession.user_id == auth_user.id,
                UserSession.revoked_at.is_(None),
            )
        )
        if sess is not None:
            sess.revoked_at = now
            sess.revocation_reason = "user_logout"
            revoked_any = True

    if body.refresh_token:
        rt_hash = hash_opaque_token(body.refresh_token)
        stmt = select(UserSession).where(UserSession.token_hash == rt_hash)
        if auth_user is not None:
            stmt = stmt.where(UserSession.user_id == auth_user.id)
        sess = db.scalar(stmt)
        if sess is not None and sess.revoked_at is None:
            sess.revoked_at = now
            sess.revocation_reason = "user_logout"
            revoked_any = True

    if revoked_any:
        db.commit()

    return MessageResponse(message="Logged out successfully.")


@router.post(
    "/logout-all",
    response_model=MessageResponse,
)
def logout_all_devices(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _revoke_user_sessions(
        db=db,
        user_id=current_user.id,
        reason="logout_all_devices",
    )
    current_user.token_version += 1
    db.commit()
    return MessageResponse(message="All active sessions have been revoked.")


@router.get(
    "/sessions",
    response_model=List[SessionInfoResponse],
)
def list_sessions(
    auth_ctx: tuple[User, Optional[str]] = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    current_user, current_sid = auth_ctx
    now = datetime.now(timezone.utc)
    rows = db.scalars(
        select(UserSession)
        .where(
            UserSession.user_id == current_user.id,
            UserSession.revoked_at.is_(None),
        )
        .order_by(UserSession.last_used_at.desc())
    ).all()
    return [
        SessionInfoResponse(
            id=row.id,
            device_name=row.device_name,
            device_platform=row.device_platform,
            created_at=row.created_at,
            last_used_at=row.last_used_at,
            expires_at=row.expires_at,
            is_current=(current_sid is not None and row.id == current_sid),
        )
        for row in rows
        if ensure_utc(row.expires_at) > now
    ]


@router.delete(
    "/sessions/{session_id}",
    response_model=MessageResponse,
)
def revoke_session(
    session_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    session = db.scalar(
        select(UserSession).where(
            UserSession.id == session_id,
            UserSession.user_id == current_user.id,
        )
    )
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session not found.",
        )
    if session.revoked_at is None:
        session.revoked_at = datetime.now(timezone.utc)
        session.revocation_reason = "revoked_by_user"
        db.commit()
    return MessageResponse(message="Session revoked.")


@router.post(
    "/change-password",
    response_model=MessageResponse,
)
def change_password(
    request: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not verify_password(request.current_password, current_user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Current password is incorrect.",
        )
    if request.new_password == request.current_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New password must be different from current password.",
        )

    now = datetime.now(timezone.utc)
    current_user.password_hash = hash_password(request.new_password)
    current_user.password_changed_at = now
    current_user.token_version += 1
    current_user.updated_at = now
    _revoke_user_sessions(
        db=db,
        user_id=current_user.id,
        reason="password_changed",
    )
    db.commit()
    return MessageResponse(message="Password changed and all sessions revoked. Please sign in again.")


@router.post(
    "/delete-account",
    response_model=MessageResponse,
)
@router.delete(
    "/me",
    response_model=MessageResponse,
)
def delete_account(
    request: DeleteAccountRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if request.confirmation.strip() != "DELETE":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Account deletion requires confirmation='DELETE'.",
        )
    if not verify_password(request.password, current_user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect password.",
        )

    uid = current_user.id
    db.execute(sql_delete(AuthActionToken).where(AuthActionToken.user_id == uid))
    db.execute(sql_delete(UserSession).where(UserSession.user_id == uid))
    db.execute(sql_delete(WorkoutSet).where(WorkoutSet.user_id == uid))
    db.execute(sql_delete(WorkoutExercise).where(WorkoutExercise.user_id == uid))
    db.execute(sql_delete(WorkoutSession).where(WorkoutSession.user_id == uid))
    db.execute(sql_delete(WorkoutRoutine).where(WorkoutRoutine.user_id == uid))
    db.execute(sql_delete(CustomExercise).where(CustomExercise.user_id == uid))
    db.execute(sql_delete(PersonalRecord).where(PersonalRecord.user_id == uid))
    db.execute(sql_delete(WaterLog).where(WaterLog.user_id == uid))
    db.execute(sql_delete(BodyweightLog).where(BodyweightLog.user_id == uid))
    db.execute(sql_delete(BodyMeasurement).where(BodyMeasurement.user_id == uid))
    db.execute(sql_delete(CustomMeasurementDef).where(CustomMeasurementDef.user_id == uid))
    db.execute(sql_delete(PantryItem).where(PantryItem.user_id == uid))
    db.execute(sql_delete(GroceryItem).where(GroceryItem.user_id == uid))
    db.execute(sql_delete(UserKitchenSettings).where(UserKitchenSettings.user_id == uid))
    db.execute(sql_delete(MealPlan).where(MealPlan.user_id == uid))
    db.execute(sql_delete(UserProgressRecord).where(UserProgressRecord.user_id == uid))
    db.execute(sql_delete(MealEntry).where(MealEntry.user_id == uid))
    db.execute(sql_delete(SavedRecipe).where(SavedRecipe.user_id == uid))
    db.execute(sql_delete(UserProfile).where(UserProfile.user_id == uid))
    custom_foods = db.scalars(select(Food).where(Food.created_by_user_id == uid)).all()
    for cf in custom_foods:
        cf.created_by_user_id = None
    db.delete(current_user)
    db.commit()
    return MessageResponse(message="Account and associated user data permanently deleted.")


@router.post(
    "/password-reset/request",
    response_model=MessageResponse,
    dependencies=[Depends(rate_limit(scope="password_reset"))],
)
def request_password_reset(
    request: PasswordResetRequest,
    db: Session = Depends(get_db),
):
    normalized_email = normalize_email(request.email)
    user = db.scalar(select(User).where(User.email == normalized_email, User.is_active.is_(True)))

    if user is not None and is_email_delivery_configured():
        now = datetime.now(timezone.utc)
        raw_token = generate_opaque_token(32)
        record = AuthActionToken(
            user_id=user.id,
            purpose="password_reset",
            token_hash=hash_opaque_token(raw_token),
            expires_at=now + timedelta(minutes=settings.password_reset_expire_minutes),
            created_at=now,
        )
        db.add(record)
        db.commit()
        try:
            send_transactional_email(
                to_email=user.email,
                subject="NutriScan AI Password Reset",
                body_text=(
                    f"Use this password reset token within {settings.password_reset_expire_minutes} minutes:\n\n"
                    f"{raw_token}\n\nIf you did not request this, ignore this email."
                ),
            )
        except EmailDeliveryNotConfiguredError:
            pass

    return MessageResponse(
        message="If an account with that email exists and email delivery is configured, reset instructions have been sent."
    )


@router.post(
    "/password-reset/confirm",
    response_model=MessageResponse,
    dependencies=[Depends(rate_limit(scope="password_reset_confirm"))],
)
def confirm_password_reset(
    request: PasswordResetConfirmRequest,
    db: Session = Depends(get_db),
):
    now = datetime.now(timezone.utc)
    token_hash = hash_opaque_token(request.token)
    record = db.scalar(
        select(AuthActionToken).where(
            AuthActionToken.token_hash == token_hash,
            AuthActionToken.purpose == "password_reset",
        )
    )
    if (
        record is None
        or record.used_at is not None
        or ensure_utc(record.expires_at) <= now
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired password reset token.",
        )

    user = db.scalar(select(User).where(User.id == record.user_id, User.is_active.is_(True)))
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired password reset token.",
        )

    record.used_at = now
    user.password_hash = hash_password(request.new_password)
    user.password_changed_at = now
    user.token_version += 1
    user.updated_at = now
    _revoke_user_sessions(db=db, user_id=user.id, reason="password_reset")
    db.commit()
    return MessageResponse(message="Password has been reset. Please sign in with your new password.")


@router.post(
    "/email-verification/request",
    response_model=MessageResponse,
    dependencies=[Depends(rate_limit(scope="email_verify"))],
)
def request_email_verification(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.email_verified:
        return MessageResponse(message="Email is already verified.")
    if not is_email_delivery_configured():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Email delivery provider is not configured on this server.",
        )

    now = datetime.now(timezone.utc)
    raw_token = generate_opaque_token(32)
    record = AuthActionToken(
        user_id=current_user.id,
        purpose="email_verify",
        token_hash=hash_opaque_token(raw_token),
        expires_at=now + timedelta(hours=settings.email_verification_expire_hours),
        created_at=now,
    )
    db.add(record)
    db.commit()

    send_transactional_email(
        to_email=current_user.email,
        subject="Verify your NutriScan AI email",
        body_text=(
            f"Use this verification token within {settings.email_verification_expire_hours} hours:\n\n"
            f"{raw_token}\n"
        ),
    )
    return MessageResponse(message="Verification email sent.")


@router.post(
    "/email-verification/confirm",
    response_model=MessageResponse,
)
def confirm_email_verification(
    request: EmailVerificationConfirmRequest,
    db: Session = Depends(get_db),
):
    now = datetime.now(timezone.utc)
    token_hash = hash_opaque_token(request.token)
    record = db.scalar(
        select(AuthActionToken).where(
            AuthActionToken.token_hash == token_hash,
            AuthActionToken.purpose == "email_verify",
        )
    )
    if (
        record is None
        or record.used_at is not None
        or ensure_utc(record.expires_at) <= now
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired email verification token.",
        )

    user = db.scalar(select(User).where(User.id == record.user_id, User.is_active.is_(True)))
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired email verification token.",
        )

    record.used_at = now
    user.email_verified = True
    user.email_verified_at = now
    user.updated_at = now
    db.commit()
    return MessageResponse(message="Email verified successfully.")


@router.get(
    "/me",
    response_model=UserResponse,
)
def get_me(
    current_user: User = Depends(get_current_user),
):
    return current_user