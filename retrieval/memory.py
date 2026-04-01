"""retrieval/memory.py — Hybrid semantic + lexical memory retrieval with ranked scoring."""
from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from db.models import AnalysisRun, IngestedSignal, KnowledgeChunk, KnowledgeDocument, Outcome, OutcomeFeedback, Recommendation

logger = logging.getLogger(__name__)

_STOP_WORDS = {"the", "and", "for", "are", "was", "with", "this", "that", "from", "have", "has", "not", "but"}


# ---------------------------------------------------------------------------
# Embedding helpers
# ---------------------------------------------------------------------------
def _get_embedding(text: str) -> list[float] | None:
    """Call OpenAI embeddings API. Returns None if unavailable or disabled."""
    try:
        from config.settings import EMBEDDING_ENABLED, EMBEDDING_MODEL, OPENAI_API_KEY
        if not EMBEDDING_ENABLED or not OPENAI_API_KEY:
            return None
        from openai import OpenAI
        client = OpenAI(api_key=OPENAI_API_KEY)
        response = client.embeddings.create(model=EMBEDDING_MODEL, input=text[:8000])
        return response.data[0].embedding
    except Exception as exc:
        logger.debug("Embedding call failed: %s", exc)
        return None


def _cosine_similarity(a: list[float], b: list[float]) -> float:
    try:
        import numpy as np
        va, vb = np.array(a), np.array(b)
        denom = np.linalg.norm(va) * np.linalg.norm(vb)
        return float(np.dot(va, vb) / denom) if denom > 0 else 0.0
    except Exception:
        return 0.0


def embed_and_store_chunk(db: Session, chunk_id: int, text: str) -> None:
    """Embed a KnowledgeChunk and persist the vector."""
    vec = _get_embedding(text)
    if vec is None:
        return
    chunk = db.get(KnowledgeChunk, chunk_id)
    if chunk:
        chunk.embedding_json = json.dumps(vec)
        db.add(chunk)
        db.commit()


# ---------------------------------------------------------------------------
# Lexical helpers
# ---------------------------------------------------------------------------
def _tokens(text: str) -> list[str]:
    return [w for w in text.lower().split() if len(w) > 2 and w not in _STOP_WORDS]


def _lex_score(text: str, tokens: list[str]) -> int:
    lower = text.lower()
    return sum(lower.count(t) for t in tokens)


def _recency_weight(created_at: datetime | None) -> float:
    """Decay weight: 1.0 for today, ~0.5 at 30 days, ~0.1 at 90 days."""
    if created_at is None:
        return 0.5
    now = datetime.now(timezone.utc)
    age_days = max(0, (now - created_at.replace(tzinfo=timezone.utc) if created_at.tzinfo is None else now - created_at).days)
    return max(0.1, 1.0 / (1.0 + age_days / 30.0))


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------
def retrieve_historical_context(
    db: Session,
    *,
    query: str,
    domain: str | None = None,
    limit: int = 8,
) -> dict[str, Any]:
    tokens = _tokens(query)
    query_vec = _get_embedding(query) if query.strip() else None

    if not tokens and query_vec is None:
        return {"prior_recommendations": [], "prior_outcomes": [], "knowledge_snippets": [], "recent_signals": []}

    return {
        "prior_recommendations": _retrieve_recommendations(db, tokens, query_vec, limit=max(2, limit // 2)),
        "prior_outcomes": _retrieve_outcomes(db, tokens, limit=max(2, limit // 2)),
        "knowledge_snippets": _retrieve_knowledge(db, tokens, query_vec, domain=domain, limit=limit),
        "recent_signals": _retrieve_signals(db, tokens, domain=domain, limit=limit),
    }


def _retrieve_recommendations(db: Session, tokens: list[str], query_vec: list[float] | None, limit: int) -> list[dict[str, Any]]:
    rows = db.scalars(select(Recommendation).order_by(desc(Recommendation.created_at)).limit(300)).all()
    # Load outcome quality per recommendation for ranking boost
    feedback_map: dict[int, float] = {}
    fb_rows = db.scalars(select(OutcomeFeedback)).all()
    for fb in fb_rows:
        prev = feedback_map.get(fb.recommendation_id, [])  # type: ignore[assignment]
        if not isinstance(prev, list):
            prev = []
        prev.append(fb.outcome_quality)
        feedback_map[fb.recommendation_id] = prev  # type: ignore[assignment]
    avg_quality: dict[int, float] = {rid: sum(qs) / len(qs) for rid, qs in feedback_map.items() if isinstance(qs, list)}  # type: ignore[union-attr]

    scored = []
    for r in rows:
        text = f"{r.title} {r.problem_statement} {r.impact}"
        lex = _lex_score(text, tokens)
        rec_age = r.created_at if hasattr(r, "created_at") else None
        recency = _recency_weight(rec_age)
        quality_boost = avg_quality.get(r.id, 0.5)
        combined = lex * recency * (0.8 + 0.4 * quality_boost)
        if combined > 0:
            scored.append((combined, r))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [
        {
            "id": r.id, "run_id": r.run_id, "title": r.title, "priority": r.priority,
            "status": r.status, "total_score": r.total_score,
            "problem_statement": r.problem_statement[:300],
            "avg_outcome_quality": round(avg_quality.get(r.id, 0.5), 3),
            "relevance_score": round(s, 3),
        }
        for s, r in scored[:limit]
    ]


def _retrieve_outcomes(db: Session, tokens: list[str], limit: int) -> list[dict[str, Any]]:
    rows = db.scalars(select(Outcome).order_by(desc(Outcome.recorded_at)).limit(200)).all()
    scored = [(s, o) for o in rows if (s := _lex_score(f"{o.metric_name} {o.notes}", tokens)) > 0]
    scored.sort(key=lambda x: x[0], reverse=True)
    return [
        {
            "initiative_id": o.initiative_id, "metric_name": o.metric_name,
            "baseline_value": o.baseline_value, "current_value": o.current_value,
            "target_value": o.target_value, "unit": o.unit, "status": o.status,
            "notes": o.notes[:200], "relevance_score": s,
        }
        for s, o in scored[:limit]
    ]


def _retrieve_knowledge(db: Session, tokens: list[str], query_vec: list[float] | None, domain: str | None, limit: int) -> list[dict[str, Any]]:
    stmt = select(KnowledgeDocument).order_by(desc(KnowledgeDocument.created_at)).limit(300)
    if domain:
        stmt = stmt.where(KnowledgeDocument.domain == domain.upper())
    docs = db.scalars(stmt).all()

    scored = []
    for doc in docs:
        tags_text = " ".join(json.loads(doc.tags_json) if doc.tags_json else [])
        lex = _lex_score(f"{doc.title} {doc.content} {tags_text}", tokens)
        recency = _recency_weight(doc.created_at)

        # Vector similarity via chunk embeddings
        sem = 0.0
        if query_vec is not None:
            for chunk in doc.chunks:
                if chunk.embedding_json:
                    try:
                        chunk_vec = json.loads(chunk.embedding_json)
                        sim = _cosine_similarity(query_vec, chunk_vec)
                        sem = max(sem, sim)
                    except Exception:
                        pass

        combined = (lex * 0.4 + sem * 10.0) * recency
        if combined > 0 or lex > 0:
            scored.append((max(combined, lex * recency), doc))

    scored.sort(key=lambda x: x[0], reverse=True)
    return [
        {
            "document_id": doc.id, "title": doc.title, "domain": doc.domain,
            "source_type": doc.source_type, "preview": doc.content[:300],
            "relevance_score": round(s, 4),
        }
        for s, doc in scored[:limit]
    ]


def _retrieve_signals(db: Session, tokens: list[str], domain: str | None, limit: int) -> list[dict[str, Any]]:
    stmt = select(IngestedSignal).order_by(desc(IngestedSignal.created_at)).limit(300)
    if domain:
        stmt = stmt.where(IngestedSignal.domain == domain)
    rows = db.scalars(stmt).all()
    scored = []
    for sig in rows:
        s = _lex_score(f"{sig.summary} {sig.entity_ref or ''} {sig.signal_type}", tokens)
        recency = _recency_weight(sig.created_at)
        combined = s * recency
        if combined > 0:
            scored.append((combined, sig))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [
        {
            "connector_name": sig.connector_name, "signal_type": sig.signal_type,
            "domain": sig.domain, "severity": sig.severity, "entity_ref": sig.entity_ref,
            "summary": sig.summary[:300], "relevance_score": round(s, 3),
        }
        for s, sig in scored[:limit]
    ]


def format_memory_for_prompt(memory: dict[str, Any]) -> str:
    lines: list[str] = []
    if memory.get("prior_recommendations"):
        lines.append("PRIOR RECOMMENDATIONS:")
        for i, r in enumerate(memory["prior_recommendations"][:4], 1):
            lines.append(f"  [{i}] [{r['priority']}] {r['title']} (score={r['total_score']}, quality={r['avg_outcome_quality']}, status={r['status']})")
    if memory.get("prior_outcomes"):
        lines.append("PRIOR OUTCOMES:")
        for i, o in enumerate(memory["prior_outcomes"][:3], 1):
            lines.append(f"  [{i}] {o['metric_name']}: {o['baseline_value']} → {o['current_value']} ({o['status']})")
    if memory.get("knowledge_snippets"):
        lines.append("KNOWLEDGE CONTEXT:")
        for i, k in enumerate(memory["knowledge_snippets"][:4], 1):
            lines.append(f"  [{i}] [{k['domain']}] {k['title']}: {k['preview'][:150]}")
    if memory.get("recent_signals"):
        lines.append("RECENT SIGNALS:")
        for i, s in enumerate(memory["recent_signals"][:4], 1):
            lines.append(f"  [{i}] [{s['severity']}] {s['connector_name']}: {s['summary'][:120]}")
    return "\n".join(lines)
