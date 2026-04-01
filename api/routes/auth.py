"""api/routes/auth.py — Auth endpoints: login, refresh, logout, user management."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from auth.jwt_auth import (
    ActorContext,
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    is_session_revoked,
    persist_session,
    require_permission,
    require_write,
    resolve_actor,
    revoke_session,
    verify_password,
)
from config.settings import JWT_ACCESS_TOKEN_EXPIRE_MINUTES, JWT_REFRESH_TOKEN_EXPIRE_MINUTES
from db.database import SessionLocal
from db.models import User

router = APIRouter(prefix="/auth", tags=["auth"])


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


class LoginRequest(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    role: str
    username: str


class RefreshRequest(BaseModel):
    refresh_token: str


class UserCreateRequest(BaseModel):
    username: str
    email: str
    password: str
    role: str = "ANALYST"


class UserResponse(BaseModel):
    id: int
    username: str
    email: str
    role: str
    is_active: bool
    created_at: datetime
    last_login_at: datetime | None = None


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    user = db.scalar(select(User).where(User.username == payload.username))
    if user is None or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid username or password.")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="User account is disabled.")
    user.last_login_at = datetime.now(timezone.utc)
    db.add(user)
    db.commit()
    token_data = {"sub": user.username, "role": user.role}
    access = create_access_token(token_data)
    refresh = create_refresh_token(token_data)
    persist_session(db, user.id, access, "access", datetime.now(timezone.utc) + timedelta(minutes=JWT_ACCESS_TOKEN_EXPIRE_MINUTES))
    persist_session(db, user.id, refresh, "refresh", datetime.now(timezone.utc) + timedelta(minutes=JWT_REFRESH_TOKEN_EXPIRE_MINUTES))
    return TokenResponse(access_token=access, refresh_token=refresh, role=user.role, username=user.username)


@router.post("/refresh", response_model=TokenResponse)
def refresh_token(payload: RefreshRequest, db: Session = Depends(get_db)) -> TokenResponse:
    if is_session_revoked(db, payload.refresh_token):
        raise HTTPException(status_code=401, detail="Refresh token has been revoked.")
    data = decode_token(payload.refresh_token)
    if data is None or data.get("type") != "refresh":
        raise HTTPException(status_code=401, detail="Invalid or expired refresh token.")
    user = db.scalar(select(User).where(User.username == data["sub"]))
    if user is None or not user.is_active:
        raise HTTPException(status_code=401, detail="User not found or inactive.")
    # Revoke old refresh token (rotation)
    revoke_session(db, payload.refresh_token)
    token_data = {"sub": user.username, "role": user.role}
    access = create_access_token(token_data)
    refresh = create_refresh_token(token_data)
    persist_session(db, user.id, access, "access", datetime.now(timezone.utc) + timedelta(minutes=JWT_ACCESS_TOKEN_EXPIRE_MINUTES))
    persist_session(db, user.id, refresh, "refresh", datetime.now(timezone.utc) + timedelta(minutes=JWT_REFRESH_TOKEN_EXPIRE_MINUTES))
    return TokenResponse(access_token=access, refresh_token=refresh, role=user.role, username=user.username)


@router.post("/logout", status_code=204, response_class=Response)
def logout(
    payload: RefreshRequest,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(resolve_actor),
) -> Response:
    revoke_session(db, payload.refresh_token)
    return Response(status_code=204)


@router.post("/users", response_model=UserResponse)
def create_user(
    payload: UserCreateRequest,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_permission("admin")),
) -> UserResponse:
    existing = db.scalar(select(User).where(User.username == payload.username))
    if existing:
        raise HTTPException(status_code=409, detail="Username already exists.")
    user = User(username=payload.username, email=payload.email, hashed_password=hash_password(payload.password), role=payload.role.upper())
    db.add(user)
    db.commit()
    db.refresh(user)
    return UserResponse(id=user.id, username=user.username, email=user.email, role=user.role, is_active=user.is_active, created_at=user.created_at)


@router.get("/users", response_model=list[UserResponse])
def list_users(db: Session = Depends(get_db), actor: ActorContext = Depends(require_permission("admin"))) -> list[UserResponse]:
    users = db.scalars(select(User).order_by(User.created_at)).all()
    return [UserResponse(id=u.id, username=u.username, email=u.email, role=u.role, is_active=u.is_active, created_at=u.created_at, last_login_at=u.last_login_at) for u in users]


@router.delete("/users/{user_id}", status_code=204, response_class=Response)
def delete_user(
    user_id: int,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_permission("admin")),
) -> Response:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found.")
    user.is_active = False
    db.add(user)
    db.commit()
    return Response(status_code=204)


@router.get("/me", response_model=UserResponse)
def get_me(db: Session = Depends(get_db), actor: ActorContext = Depends(resolve_actor)) -> UserResponse:
    user = db.scalar(select(User).where(User.username == actor.actor))
    if user is None:
        raise HTTPException(status_code=404, detail="User not found.")
    return UserResponse(id=user.id, username=user.username, email=user.email, role=user.role, is_active=user.is_active, created_at=user.created_at, last_login_at=user.last_login_at)
