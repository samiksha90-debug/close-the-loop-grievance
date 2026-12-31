"""Tests for Gemini AI integration guards, embedding similarity, and extended audit proof."""

from __future__ import annotations

from fastapi.testclient import TestClient

from backend.main import app
from backend.services.embedding_service import cosine_similarity
from config.config import settings


def test_cosine_similarity_math():
    assert round(cosine_similarity([1.0, 0.0, 0.0], [1.0, 0.0, 0.0]), 4) == 1.0
    assert round(cosine_similarity([1.0, 0.0, 0.0], [0.0, 1.0, 0.0]), 4) == 0.0
    assert cosine_similarity([], [1.0]) == 0.0


def test_ai_status_and_no_mock_fallback(monkeypatch):
    client = TestClient(app)

    # /ai/status never exposes API key
    status_res = client.get("/api/v1/ai/status")
    assert status_res.status_code == 200
    body = status_res.json()
    assert "gemini_configured" in body
    assert "GEMINI_API_KEY" not in str(body)
    assert body["gemini_model"] == settings.GEMINI_MODEL

    # Without GEMINI_API_KEY, AI endpoints must return 503 (never fake mock data)
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "")
    assert client.post("/api/v1/ai/analyze", json={
        "title": "Water leak",
        "description": "Main pipe burst near park gate",
    }).status_code == 503

    assert client.get("/api/v1/ai/similar?q=water+pipe+leak").status_code == 503
    assert client.post("/api/v1/ai/chat", json={"message": "How do I track a complaint?"}).status_code == 503
