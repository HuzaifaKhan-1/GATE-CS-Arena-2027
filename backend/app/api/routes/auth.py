from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.auth import (
    create_access_token,
    get_current_user,
    hash_password,
    normalize_email,
    verify_password,
)
from app.core.config import get_settings
from app.core.database import DATABASE_URL, get_db
from app.models.models import User
from app.schemas.schemas import (
    TokenOut,
    UserLogin,
    UserOut,
    UserRegister,
    UserSettingsUpdate,
)

router = APIRouter(prefix="/auth", tags=["auth"])
settings = get_settings()


@router.get("/config")
def auth_config():
    return {
        "supabase_configured": bool(settings.SUPABASE_URL and settings.SUPABASE_ANON_KEY),
        "allow_dev_auth": settings.ALLOW_DEV_AUTH,
        "supabase_url": settings.SUPABASE_URL or None,
        "database_persistent": not DATABASE_URL.startswith("sqlite"),
        "app_env": settings.APP_ENV,
    }


@router.post("/register", response_model=TokenOut, status_code=status.HTTP_201_CREATED)
def register(payload: UserRegister, db: Session = Depends(get_db)):
    email = normalize_email(payload.email)
    existing = db.query(User).filter(func.lower(User.email) == email).first()
    if existing:
        raise HTTPException(status_code=400, detail="Email is already registered. Please sign in instead.")
    user = User(
        email=email,
        password_hash=hash_password(payload.password),
        full_name=payload.full_name.strip(),
        target_year=payload.target_year,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    token = create_access_token(user.id, user.email)
    return TokenOut(access_token=token, user=UserOut.model_validate(user))


@router.post("/login", response_model=TokenOut)
def login(payload: UserLogin, db: Session = Depends(get_db)):
    email = normalize_email(payload.email)
    user = db.query(User).filter(func.lower(User.email) == email).first()
    if not user:
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    if not user.password_hash:
        raise HTTPException(
            status_code=401,
            detail="This account uses external auth or has no local password set.",
        )
    if not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    token = create_access_token(user.id, user.email)
    return TokenOut(access_token=token, user=UserOut.model_validate(user))


@router.get("/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)):
    return UserOut.model_validate(current_user)


@router.patch("/settings", response_model=UserOut)
def update_settings(
    payload: UserSettingsUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.full_name is not None:
        current_user.full_name = payload.full_name
    if payload.target_year is not None:
        current_user.target_year = payload.target_year
    if payload.daily_study_goal_hours is not None:
        current_user.daily_study_goal_hours = payload.daily_study_goal_hours
    db.commit()
    db.refresh(current_user)
    return UserOut.model_validate(current_user)
