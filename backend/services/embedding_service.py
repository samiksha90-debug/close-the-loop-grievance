"""Semantic embedding storage and cosine similarity search using numpy."""

from __future__ import annotations

import json
from typing import Any

import numpy as np
from sqlalchemy.orm import Session

from backend.services.gemini_service import embed_text, is_gemini_configured
from config.config import settings
from database.models import Grievance, GrievanceEmbedding


def cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    a = np.asarray(vec_a, dtype=np.float32)
    b = np.asarray(vec_b, dtype=np.float32)
    if a.size == 0 or b.size == 0 or a.size != b.size:
        return 0.0
    denom = float(np.linalg.norm(a) * np.linalg.norm(b))
    if denom == 0.0:
        return 0.0
    return float(np.dot(a, b) / denom)


def store_grievance_embedding(
    db: Session,
    grievance: Grievance,
    vector: list[float],
    source_text: str,
    model_name: str | None = None,
) -> GrievanceEmbedding:
    existing = (
        db.query(GrievanceEmbedding)
        .filter(GrievanceEmbedding.grievance_id == grievance.id)
        .first()
    )
    payload = json.dumps(vector)
    if existing:
        existing.embedding_json = payload
        existing.model_name = model_name or settings.GEMINI_EMBEDDING_MODEL
        existing.source_text = source_text[:1000]
        db.flush()
        return existing

    rec = GrievanceEmbedding(
        grievance_id=grievance.id,
        model_name=model_name or settings.GEMINI_EMBEDDING_MODEL,
        source_text=source_text[:1000],
        embedding_json=payload,
    )
    db.add(rec)
    db.flush()
    return rec


def find_similar_by_vector(
    db: Session,
    query_vector: list[float],
    exclude_grievance_id: int | None = None,
    min_score: float = 0.0,
    limit: int = 5,
) -> list[dict[str, Any]]:
    rows = db.query(GrievanceEmbedding).all()
    scored: list[tuple[float, GrievanceEmbedding]] = []
    for row in rows:
        if exclude_grievance_id is not None and row.grievance_id == exclude_grievance_id:
            continue
        try:
            vec = json.loads(row.embedding_json)
        except json.JSONDecodeError:
            continue
        score = cosine_similarity(query_vector, vec)
        if score >= min_score:
            scored.append((score, row))

    scored.sort(key=lambda item: item[0], reverse=True)
    results: list[dict[str, Any]] = []
    for score, row in scored[: max(1, min(limit, 25))]:
        g = db.query(Grievance).filter(Grievance.id == row.grievance_id).first()
        if not g:
            continue
        results.append(
            {
                "grievance_id": g.id,
                "tracking_id": g.tracking_id,
                "title": g.title,
                "category": g.category,
                "status": g.status,
                "ward": g.ward,
                "similarity_score": round(score, 4),
            }
        )
    return results


def embed_and_check_duplicates(
    db: Session,
    grievance: Grievance,
) -> dict[str, Any]:
    """Compute embedding via Gemini and return duplicate matches above threshold."""
    if not is_gemini_configured():
        return {"enabled": False, "duplicates": []}

    text = f"{grievance.title}\n{grievance.description}\n{grievance.location_text or ''}".strip()
    vec = embed_text(text)
    dupes = find_similar_by_vector(
        db=db,
        query_vector=vec,
        exclude_grievance_id=grievance.id,
        min_score=settings.DUPLICATE_SIMILARITY_THRESHOLD,
        limit=5,
    )
    store_grievance_embedding(db, grievance, vec, text)
    return {"enabled": True, "duplicates": dupes}
