"""api/routes/memory.py — Historical memory retrieval endpoint."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from auth.jwt_auth import resolve_actor
from db.database import SessionLocal
from retrieval.memory import retrieve_historical_context

router = APIRouter(prefix="/memory", tags=["memory"])


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@router.get("/search")
def memory_search(
    q: str = Query(..., min_length=2),
    domain: str | None = None,
    limit: int = Query(default=8, ge=1, le=30),
    db: Session = Depends(get_db),
    actor=Depends(resolve_actor),
) -> dict[str, Any]:
    return retrieve_historical_context(db, query=q, domain=domain, limit=limit)
