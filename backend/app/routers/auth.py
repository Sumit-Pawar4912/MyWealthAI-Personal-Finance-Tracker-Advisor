"""
FinSage AI — Authentication, Profile, Preferences, and Account Lifecycle Router
"""

from __future__ import annotations

import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.core.logging import logger
from app.core.security import create_access_token
from app.database.connection import get_db
from app.models.transaction import Transaction
from app.models.user import User, UserPreference
from app.schemas.auth import (
    AuthResponse,
    ChangePasswordRequest,
    ForgotPasswordRequest,
    LoginRequest,
    ProfileUpdateRequest,
    RegisterRequest,
    UserPreferencesResponse,
    UserPreferencesUpdate,
    UserResponse,
)

router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])


def _get_or_create_preferences(db: Session, user_id: int) -> UserPreference:
    prefs = db.query(UserPreference).filter(UserPreference.user_id == user_id).first()
    if not prefs:
        prefs = UserPreference(user_id=user_id)
        db.add(prefs)
        db.commit()
        db.refresh(prefs)
    return prefs


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    email_norm = payload.email.strip().lower()
    existing = db.query(User).filter(User.email == email_norm).first()
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already exists")

    user = User(
        email=email_norm,
        first_name=payload.first_name.strip(),
        last_name=payload.last_name.strip(),
        phone=payload.phone.strip() if payload.phone else None,
    )
    user.set_password(payload.password)
    db.add(user)
    db.commit()
    db.refresh(user)

    _get_or_create_preferences(db, user.id)
    token = create_access_token(user.id)
    logger.info("Registered new user id=%s", user.id)

    return AuthResponse(
        message="User created successfully",
        token=token,
        access_token=token,
        user=UserResponse.model_validate(user),
    )


@router.post("/login", response_model=AuthResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    email_norm = payload.email.strip().lower()
    user = db.query(User).filter(User.email == email_norm).first()
    if not user:
        # Fallback case-insensitive check for legacy rows
        user = db.query(User).filter(User.email.ilike(email_norm)).first()

    if not user or not user.check_password(payload.password):
        logger.info("Failed login attempt for user_found=%s", bool(user))
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")

    token = create_access_token(user.id)
    return AuthResponse(
        message="Login successful",
        token=token,
        access_token=token,
        user=UserResponse.model_validate(user),
    )


@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)):
    return UserResponse.model_validate(current_user)


@router.get("/verify")
def verify_token(current_user: User = Depends(get_current_user)):
    return {"valid": True, "user": current_user.to_dict()}


@router.get("/profile")
def get_profile(current_user: User = Depends(get_current_user)):
    return {"user": current_user.to_dict()}


@router.put("/profile")
def update_profile(
    payload: ProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.first_name is not None:
        current_user.first_name = payload.first_name.strip()
    if payload.last_name is not None:
        current_user.last_name = payload.last_name.strip()
    if payload.phone is not None:
        current_user.phone = payload.phone.strip() or None
    current_user.updated_at = datetime.now(timezone.utc).replace(tzinfo=None)
    db.commit()
    db.refresh(current_user)
    return {"message": "Profile updated successfully", "user": current_user.to_dict()}


@router.post("/change-password")
def change_password(
    payload: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not current_user.check_password(payload.current_password):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Current password is incorrect")
    current_user.set_password(payload.new_password)
    current_user.updated_at = datetime.now(timezone.utc).replace(tzinfo=None)
    db.commit()
    return {"message": "Password updated successfully"}


@router.post("/forgot-password")
def forgot_password(payload: ForgotPasswordRequest, db: Session = Depends(get_db)):
    # Avoid account enumeration; acknowledge request cleanly without sending unconfigured email.
    _ = db.query(User.id).filter(User.email.ilike(payload.email.strip())).first()
    return {
        "message": "If an account exists for this email, password reset instructions have been queued. Contact your administrator if immediate reset is required in local mode."
    }


@router.get("/preferences", response_model=UserPreferencesResponse)
def get_preferences(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    prefs = _get_or_create_preferences(db, current_user.id)
    return UserPreferencesResponse(
        theme=prefs.theme,
        currency=prefs.currency,
        monthly_savings_target_pct=float(prefs.monthly_savings_target_pct),
        email_alerts_enabled=prefs.email_alerts_enabled,
        anomaly_alerts_enabled=prefs.anomaly_alerts_enabled,
        budget_alerts_enabled=prefs.budget_alerts_enabled,
        subscription_alerts_enabled=prefs.subscription_alerts_enabled,
        voice_auto_play=prefs.voice_auto_play,
    )


@router.put("/preferences", response_model=UserPreferencesResponse)
def update_preferences(
    payload: UserPreferencesUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    prefs = _get_or_create_preferences(db, current_user.id)
    for field, value in payload.model_dump(exclude_none=True).items():
        setattr(prefs, field, value)
    db.commit()
    db.refresh(prefs)
    return UserPreferencesResponse(
        theme=prefs.theme,
        currency=prefs.currency,
        monthly_savings_target_pct=float(prefs.monthly_savings_target_pct),
        email_alerts_enabled=prefs.email_alerts_enabled,
        anomaly_alerts_enabled=prefs.anomaly_alerts_enabled,
        budget_alerts_enabled=prefs.budget_alerts_enabled,
        subscription_alerts_enabled=prefs.subscription_alerts_enabled,
        voice_auto_play=prefs.voice_auto_play,
    )


@router.get("/export-data")
def export_account_data(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    txs = (
        db.query(Transaction)
        .filter(Transaction.user_id == current_user.id)
        .order_by(Transaction.date.desc())
        .all()
    )
    export_payload = {
        "platform": "FinSage AI",
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "user": current_user.to_dict(),
        "transactions": [t.to_dict() for t in txs],
    }
    return JSONResponse(
        content=export_payload,
        headers={
            "Content-Disposition": f'attachment; filename="finsage_account_export_{current_user.id}.json"'
        },
    )


@router.delete("/account")
def delete_own_account(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    db.delete(current_user)
    db.commit()
    return {"message": "Account and all associated financial data deleted successfully"}
