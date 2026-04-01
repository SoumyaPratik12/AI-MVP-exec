"""auth/jwt_auth.py — JWT auth with refresh tokens, session revocation, and permission gating."""
from __future__ import annotations

import hashlib
import logging
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Callable

from fastapi import Depends, Header, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from config.settings import (
    ALLOW_INSECURE_DEV_AUTH,
    AUTH_ENABLED,
    DEFAULT_ACTOR_ROLE,
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES,
    JWT_ALGORITHM,
    JWT_ENABLED,
    JWT_REFRESH_TOKEN_EXPIRE_MINUTES,
    JWT_SECRET_KEY,
    WRITE_ALLOWED_ROLES,
)

logger = logging.getLogger(__name__)

_bearer = HTTPBearer(auto_error=False)

# ---------------------------------------------------------------------------
# Permission matrix — maps action names to allowed roles
# ---------------------------------------------------------------------------
PERMISSION_MATRIX: dict[str, set[str]] = {
    "read": {"ANALYST", "CEO", "CTO", "CPO", "ADMIN"},
    "write": set(WRITE_ALLOWED_ROLES),
    "approve": {"CEO", "ADMIN"},
    "admin": {"ADMIN"},
    "feedback": {"CEO", "CTO", "CPO", "ADMIN", "ANALYST"},
    "cto": {"CTO", "CEO", "ADMIN"},
    "cpo": {"CPO", "CEO", "ADMIN"},
}


# ---------------------------------------------------------------------------
# Lazy imports
# ---------------------------------------------------------------------------
def _jose():
    from jose import JWTError, jwt
    return jwt, JWTError


def _passlib():
    from passlib.context import CryptContext
    return CryptContext(schemes=["bcrypt"], deprecated="auto")


# ---------------------------------------------------------------------------
# Password helpers
# ---------------------------------------------------------------------------
def hash_password(plain: str) -> str:
    return _passlib().hash(plain)


def verify_password(plain: str, hashed: str) -> bool:
    return _passlib().verify(plain, hashed)


# ---------------------------------------------------------------------------
# Token helpers
# ---------------------------------------------------------------------------
def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def create_access_token(data: dict[str, Any], expires_minutes: int | None = None) -> str:
    jwt_mod, _ = _jose()
    payload = data.copy()
    payload["exp"] = datetime.now(timezone.utc) + timedelta(minutes=expires_minutes or JWT_ACCESS_TOKEN_EXPIRE_MINUTES)
    payload["type"] = "access"
    return jwt_mod.encode(payload, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)


def create_refresh_token(data: dict[str, Any]) -> str:
    jwt_mod, _ = _jose()
    payload = data.copy()
    payload["exp"] = datetime.now(timezone.utc) + timedelta(minutes=JWT_REFRESH_TOKEN_EXPIRE_MINUTES)
    payload["type"] = "refresh"
    return jwt_mod.encode(payload, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)


def decode_token(token: str) -> dict[str, Any] | None:
    jwt_mod, JWTError = _jose()
    try:
        return jwt_mod.decode(token, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM])
    except JWTError:
        return None


def persist_session(db, user_id: int, token: str, token_type: str, expires_at: datetime) -> None:
    """Persist a session record for revocation tracking."""
    try:
        from db.models import UserSession
        db.add(UserSession(
            user_id=user_id,
            token_hash=_token_hash(token),
            token_type=token_type,
            expires_at=expires_at,
        ))
        db.commit()
    except Exception as exc:
        logger.warning("Could not persist session: %s", exc)


def revoke_session(db, token: str) -> bool:
    """Mark a session as revoked. Returns True if found."""
    try:
        from sqlalchemy import select
        from db.models import UserSession
        session = db.scalar(select(UserSession).where(UserSession.token_hash == _token_hash(token)))
        if session is None:
            return False
        session.revoked = True
        session.revoked_at = datetime.now(timezone.utc)
        db.add(session)
        db.commit()
        return True
    except Exception as exc:
        logger.warning("Could not revoke session: %s", exc)
        return False


def is_session_revoked(db, token: str) -> bool:
    try:
        from sqlalchemy import select
        from db.models import UserSession
        session = db.scalar(select(UserSession).where(UserSession.token_hash == _token_hash(token)))
        return session is not None and session.revoked
    except Exception:
        return False


# ---------------------------------------------------------------------------
# Actor context
# ---------------------------------------------------------------------------
@dataclass
class ActorContext:
    actor: str
    role: str


# ---------------------------------------------------------------------------
# FastAPI dependencies
# ---------------------------------------------------------------------------
def resolve_actor(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
    x_actor_name: str | None = Header(default=None, alias="X-Actor-Name"),
    x_actor_role: str | None = Header(default=None, alias="X-Actor-Role"),
) -> ActorContext:
    actor_name = (x_actor_name or "system").strip() or "system"

    if JWT_ENABLED and JWT_SECRET_KEY:
        if credentials and credentials.credentials:
            payload = decode_token(credentials.credentials)
            if payload is None:
                raise HTTPException(status_code=401, detail="Invalid or expired JWT token.")
            if payload.get("type") != "access":
                raise HTTPException(status_code=401, detail="Access token required.")
            return ActorContext(actor=payload.get("sub", actor_name), role=payload.get("role", DEFAULT_ACTOR_ROLE).upper())
        raise HTTPException(status_code=401, detail="JWT token required.")

    from config.settings import APP_API_KEY
    if AUTH_ENABLED:
        if not APP_API_KEY:
            raise HTTPException(status_code=503, detail="Auth is enabled but APP_API_KEY is not configured.")
        if x_api_key != APP_API_KEY:
            raise HTTPException(status_code=401, detail="Invalid or missing API key.")
        role = (x_actor_role or DEFAULT_ACTOR_ROLE).strip().upper() or DEFAULT_ACTOR_ROLE
        return ActorContext(actor=actor_name, role=role)

    if not ALLOW_INSECURE_DEV_AUTH:
        raise HTTPException(status_code=503, detail="Auth is disabled. Set ALLOW_INSECURE_DEV_AUTH=true for local development.")
    role = (x_actor_role or DEFAULT_ACTOR_ROLE).strip().upper() or DEFAULT_ACTOR_ROLE
    return ActorContext(actor=actor_name, role=role)


def require_write(actor: ActorContext = Depends(resolve_actor)) -> ActorContext:
    if actor.role not in WRITE_ALLOWED_ROLES:
        raise HTTPException(status_code=403, detail=f"Role '{actor.role}' is not permitted to modify state.")
    return actor


def require_permission(action: str) -> Callable:
    """Factory that returns a FastAPI dependency checking a named permission."""
    allowed = PERMISSION_MATRIX.get(action, set())

    def _check(actor: ActorContext = Depends(resolve_actor)) -> ActorContext:
        if actor.role not in allowed:
            raise HTTPException(status_code=403, detail=f"Role '{actor.role}' cannot perform '{action}'.")
        return actor

    return _check


require_admin = require_permission("admin")
