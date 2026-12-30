from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.database.session import get_db
from app.models import User, UserRole
from app.schemas import (
    AuthResponse,
    ChangePasswordRequest,
    ForgotPasswordRequest,
    LoginRequest,
    ProfileUpdateRequest,
    RegisterRequest,
    ResetPasswordRequest,
    UserOut,
)
from app.services.audit import log_audit
from app.utils.deps import get_client_ip, get_current_user
from app.utils.security import (
    create_access_token,
    generate_reset_token,
    hash_password,
    hash_reset_token,
    verify_password,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, request: Request, db: Session = Depends(get_db)):
    if payload.role == UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator accounts cannot be self-registered.",
        )

    existing = db.scalar(select(User).where(User.email == payload.email))
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email address already exists.",
        )

    user = User(
        full_name=payload.full_name,
        email=payload.email,
        phone=payload.phone,
        password_hash=hash_password(payload.password),
        role=payload.role.value,
        department=payload.department,
        identifier_code=payload.identifier_code,
        is_active=True,
        last_login_at=datetime.now(timezone.utc),
    )
    db.add(user)
    db.flush()

    log_audit(
        db,
        user_id=user.id,
        action="USER_REGISTERED",
        entity_type="USER",
        entity_id=user.id,
        summary=f"Registered {user.role} account for {user.email}",
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(user)

    token = create_access_token(subject=str(user.id), role=user.role)
    return AuthResponse(
        access_token=token,
        expires_in_minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES,
        user=UserOut.model_validate(user),
    )


@router.post("/login", response_model=AuthResponse)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == payload.email))
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email address or password.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account is inactive. Please contact a laboratory administrator.",
        )

    user.last_login_at = datetime.now(timezone.utc)
    log_audit(
        db,
        user_id=user.id,
        action="USER_LOGIN",
        entity_type="USER",
        entity_id=user.id,
        summary=f"{user.email} signed in ({user.role})",
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(user)

    token = create_access_token(subject=str(user.id), role=user.role)
    return AuthResponse(
        access_token=token,
        expires_in_minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES,
        user=UserOut.model_validate(user),
    )


@router.post("/logout")
def logout(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    log_audit(
        db,
        user_id=current_user.id,
        action="USER_LOGOUT",
        entity_type="USER",
        entity_id=current_user.id,
        summary=f"{current_user.email} signed out",
        ip_address=get_client_ip(request),
    )
    db.commit()
    return {"message": "Signed out successfully."}


@router.get("/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)):
    return UserOut.model_validate(current_user)


@router.put("/profile", response_model=UserOut)
def update_profile(
    payload: ProfileUpdateRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.full_name is not None:
        current_user.full_name = payload.full_name.strip()
    if payload.phone is not None:
        current_user.phone = payload.phone
    if payload.department is not None:
        current_user.department = payload.department.strip() or None
    if payload.identifier_code is not None:
        current_user.identifier_code = payload.identifier_code.strip() or None
    if payload.specialization is not None:
        current_user.specialization = payload.specialization.strip() or None

    log_audit(
        db,
        user_id=current_user.id,
        action="PROFILE_UPDATED",
        entity_type="USER",
        entity_id=current_user.id,
        summary=f"Updated profile for {current_user.email}",
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(current_user)
    return UserOut.model_validate(current_user)


@router.post("/change-password")
def change_password(
    payload: ChangePasswordRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not verify_password(payload.current_password, current_user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect.",
        )
    if verify_password(payload.new_password, current_user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New password must be different from the current password.",
        )

    current_user.password_hash = hash_password(payload.new_password)
    log_audit(
        db,
        user_id=current_user.id,
        action="PASSWORD_CHANGED",
        entity_type="USER",
        entity_id=current_user.id,
        summary=f"Password updated for {current_user.email}",
        ip_address=get_client_ip(request),
    )
    db.commit()
    return {"message": "Password changed successfully."}


@router.post("/forgot-password")
def forgot_password(payload: ForgotPasswordRequest, request: Request, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == payload.email, User.is_active.is_(True)))
    reset_token_preview = None
    if user:
        raw_token, token_hash, expires_at = generate_reset_token()
        user.reset_token_hash = token_hash
        user.reset_token_expires_at = expires_at
        log_audit(
            db,
            user_id=user.id,
            action="PASSWORD_RESET_REQUESTED",
            entity_type="USER",
            entity_id=user.id,
            summary=f"Generated single-use reset token for {user.email}",
            ip_address=get_client_ip(request),
        )
        db.commit()
        # In academic/local Docker evaluation without SMTP, expose token hint only when APP_ENV != strict_prod
        if settings.APP_ENV.lower() in ("development", "demo", "production"):
            reset_token_preview = raw_token

    response = {
        "message": (
            "If an active account matches that email, a single-use password reset token has been generated."
        ),
        "expires_in_minutes": settings.RESET_TOKEN_EXPIRE_MINUTES,
    }
    if reset_token_preview:
        response["reset_token"] = reset_token_preview
        response["note"] = "SMTP is not configured in this deployment; use this token on the Reset Password screen."
    return response


@router.post("/reset-password")
def reset_password(payload: ResetPasswordRequest, request: Request, db: Session = Depends(get_db)):
    token_hash = hash_reset_token(payload.token.strip())
    user = db.scalar(select(User).where(User.reset_token_hash == token_hash))
    now = datetime.now(timezone.utc)
    if (
        not user
        or not user.reset_token_expires_at
        or user.reset_token_expires_at < now
        or not user.is_active
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Reset token is invalid or has expired.",
        )

    user.password_hash = hash_password(payload.new_password)
    user.reset_token_hash = None
    user.reset_token_expires_at = None
    log_audit(
        db,
        user_id=user.id,
        action="PASSWORD_RESET_COMPLETED",
        entity_type="USER",
        entity_id=user.id,
        summary=f"Password reset completed for {user.email}",
        ip_address=get_client_ip(request),
    )
    db.commit()
    return {"message": "Password has been reset successfully. You can now sign in."}
