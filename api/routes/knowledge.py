"""api/routes/knowledge.py — /knowledge/* endpoints."""
from __future__ import annotations

import json
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from auth.jwt_auth import ActorContext, require_write
from db.database import SessionLocal
from db.models import KnowledgeChunk, KnowledgeDocument

router = APIRouter(prefix="/knowledge", tags=["knowledge"])


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _load_json(text: str, fallback: Any) -> Any:
    try:
        return json.loads(text)
    except Exception:
        return fallback


def _parse_tags(raw: str) -> list[str]:
    v = _load_json(raw, [])
    return [str(i) for i in v] if isinstance(v, list) else []


def _json_default(value: Any):
    if hasattr(value, "item"):
        return value.item()
    if hasattr(value, "isoformat"):
        return value.isoformat()
    raise TypeError(f"Not serializable: {type(value)}")


def _chunk_text(content: str, chunk_size: int = 600) -> list[str]:
    normalized = content.replace("\r\n", "\n").strip()
    if not normalized:
        return []
    paragraphs = [p.strip() for p in normalized.split("\n\n") if p.strip()]
    chunks: list[str] = []
    for para in paragraphs:
        if len(para) <= chunk_size:
            chunks.append(para)
            continue
        words = para.split()
        current: list[str] = []
        cur_len = 0
        for word in words:
            proj = cur_len + len(word) + (1 if current else 0)
            if proj > chunk_size and current:
                chunks.append(" ".join(current))
                current = [word]
                cur_len = len(word)
            else:
                current.append(word)
                cur_len = proj
        if current:
            chunks.append(" ".join(current))
    return chunks or [normalized[:chunk_size]]


def _score_text(text: str, tokens: list[str]) -> int:
    lower = text.lower()
    return sum(lower.count(t) for t in tokens if t)


class KnowledgeDocumentCreateRequest(BaseModel):
    domain: str = "product"
    source_type: str
    title: str
    content: str
    tags: list[str] = Field(default_factory=list)
    external_reference: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class KnowledgeDocumentResponse(BaseModel):
    id: int
    created_at: datetime
    domain: str
    source_type: str
    title: str
    content: str
    tags: list[str]
    external_reference: str | None
    status: str
    created_by: str
    metadata: dict[str, Any]
    chunk_count: int
    preview: str


class KnowledgeSearchHitResponse(BaseModel):
    document_id: int
    title: str
    domain: str
    source_type: str
    tags: list[str]
    preview: str
    score: int


class KnowledgeSearchResponse(BaseModel):
    query: str
    results: list[KnowledgeSearchHitResponse]


def _serialize_doc(record: KnowledgeDocument) -> KnowledgeDocumentResponse:
    return KnowledgeDocumentResponse(
        id=record.id, created_at=record.created_at, domain=record.domain,
        source_type=record.source_type, title=record.title, content=record.content,
        tags=_parse_tags(record.tags_json), external_reference=record.external_reference,
        status=record.status, created_by=record.created_by,
        metadata=_load_json(record.metadata_json, {}),
        chunk_count=len(record.chunks), preview=record.content[:240],
    )


def _create_doc(db: Session, payload: KnowledgeDocumentCreateRequest, actor: ActorContext) -> KnowledgeDocument:
    record = KnowledgeDocument(
        domain=payload.domain.upper(), source_type=payload.source_type, title=payload.title,
        external_reference=payload.external_reference, status="ACTIVE", created_by=actor.actor,
        tags_json=json.dumps(payload.tags), metadata_json=json.dumps(payload.metadata, default=_json_default),
        content=payload.content,
    )
    db.add(record)
    db.flush()
    for idx, chunk in enumerate(_chunk_text(payload.content)):
        chunk_record = KnowledgeChunk(document_id=record.id, chunk_index=idx, content=chunk, token_count=len(chunk.split()))
        db.add(chunk_record)
        db.flush()
        # Async embed — best effort
        try:
            from retrieval.memory import embed_and_store_chunk
            embed_and_store_chunk(db, chunk_record.id, chunk)
        except Exception:
            pass
    db.commit()
    db.refresh(record)
    return record


@router.post("/documents", response_model=KnowledgeDocumentResponse)
def create_knowledge_document(payload: KnowledgeDocumentCreateRequest, db: Session = Depends(get_db), actor: ActorContext = Depends(require_write)) -> KnowledgeDocumentResponse:
    record = _create_doc(db, payload, actor)
    return _serialize_doc(record)


@router.get("/documents", response_model=list[KnowledgeDocumentResponse])
def list_knowledge_documents(limit: int = Query(default=20, ge=1, le=100), q: str | None = None, domain: str | None = None, db: Session = Depends(get_db)) -> list[KnowledgeDocumentResponse]:
    query = select(KnowledgeDocument).order_by(desc(KnowledgeDocument.created_at)).limit(200)
    if domain:
        query = query.where(KnowledgeDocument.domain == domain.upper())
    records = list(db.scalars(query).all())
    if q:
        tokens = [t for t in q.lower().split() if len(t) > 2]
        records = [r for r in records if _score_text(f"{r.title} {r.content}", tokens) > 0]
    return [_serialize_doc(r) for r in records[:limit]]


@router.get("/documents/{document_id}", response_model=KnowledgeDocumentResponse)
def get_knowledge_document(document_id: int, db: Session = Depends(get_db)) -> KnowledgeDocumentResponse:
    record = db.get(KnowledgeDocument, document_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Knowledge document not found.")
    return _serialize_doc(record)


@router.get("/search", response_model=KnowledgeSearchResponse)
def search_knowledge(q: str = Query(..., min_length=2), domain: str | None = None, limit: int = Query(default=10, ge=1, le=50), db: Session = Depends(get_db)) -> KnowledgeSearchResponse:
    tokens = [t for t in q.lower().split() if len(t) > 2]
    stmt = select(KnowledgeDocument).order_by(desc(KnowledgeDocument.created_at)).limit(200)
    if domain:
        stmt = stmt.where(KnowledgeDocument.domain == domain.upper())
    docs = db.scalars(stmt).all()
    hits = []
    for doc in docs:
        score = _score_text(f"{doc.title} {doc.content} {' '.join(_parse_tags(doc.tags_json))}", tokens)
        if score > 0:
            hits.append(KnowledgeSearchHitResponse(document_id=doc.id, title=doc.title, domain=doc.domain, source_type=doc.source_type, tags=_parse_tags(doc.tags_json), preview=doc.content[:240], score=score))
    hits.sort(key=lambda h: h.score, reverse=True)
    return KnowledgeSearchResponse(query=q, results=hits[:max(1, min(limit, 50))])
