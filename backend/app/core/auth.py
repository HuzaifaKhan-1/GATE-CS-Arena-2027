from datetime import datetime, timedelta, timezone
from typing import Optional
import bcrypt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.models.models import User

settings = get_settings()
security = HTTPBearer(auto_error=False)

DEFAULT_LOCAL_EMAIL = "aspirant@gate2027.local"


def normalize_email(email: str) -> str:
    return email.strip().lower()


def hash_password(password: str) -> str:
    pw_bytes = password.encode("utf-8")[:72]
    return bcrypt.hashpw(pw_bytes, bcrypt.gensalt()).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    pw_bytes = plain_password.encode("utf-8")[:72]
    return bcrypt.checkpw(pw_bytes, hashed_password.encode("utf-8"))


def create_access_token(user_id: str, email: str, expires_delta: Optional[timedelta] = None) -> str:
    expire = datetime.now(timezone.utc) + (expires_delta or timedelta(days=90))
    payload = {
        "sub": user_id,
        "email": normalize_email(email),
        "exp": expire,
        "iss": "gate-cs-arena-2027",
    }
    return jwt.encode(payload, settings.LOCAL_JWT_SECRET, algorithm="HS256")


def decode_token(token: str) -> dict:
    # Try Supabase JWT secret first if configured, then local JWT secret
    secrets = []
    if settings.SUPABASE_JWT_SECRET:
        secrets.append((settings.SUPABASE_JWT_SECRET, {"verify_aud": False}))
    secrets.append((settings.LOCAL_JWT_SECRET, {"verify_aud": False}))

    last_err = None
    for secret, options in secrets:
        try:
            return jwt.decode(token, secret, algorithms=["HS256"], options=options)
        except JWTError as exc:
            last_err = exc
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=f"Invalid or expired authentication token: {last_err}",
    )


def get_or_create_default_user(db: Session) -> User:
    user = db.query(User).filter(User.email == DEFAULT_LOCAL_EMAIL).first()
    if not user:
        user = User(
            email=DEFAULT_LOCAL_EMAIL,
            full_name="GATE 2027 Aspirant",
            target_year=2027,
            daily_study_goal_hours=6.0,
            password_hash=hash_password("gate2027"),
        )
        db.add(user)
        db.commit()
        db.refresh(user)
    return user


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    db: Session = Depends(get_db),
) -> User:
    if credentials and credentials.credentials:
        payload = decode_token(credentials.credentials)
        sub = payload.get("sub")
        raw_email = payload.get("email")
        email = normalize_email(raw_email) if isinstance(raw_email, str) and raw_email.strip() else None

        user = None
        if sub:
            user = db.query(User).filter((User.id == sub) | (User.supabase_uid == sub)).first()
        if not user and email:
            user = db.query(User).filter(func.lower(User.email) == email).first()
            if user and sub and user.id != sub and not user.supabase_uid:
                user.supabase_uid = sub
                db.commit()
                db.refresh(user)

        if not user and email:
            # Auto-provision user authenticated via Supabase Auth
            user = User(
                supabase_uid=sub,
                email=email,
                full_name=payload.get("user_metadata", {}).get("full_name") or email.split("@")[0],
                target_year=2027,
            )
            db.add(user)
            db.commit()
            db.refresh(user)

        if not user:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
        return user

    if settings.ALLOW_DEV_AUTH:
        return get_or_create_default_user(db)

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentication required",
    )
