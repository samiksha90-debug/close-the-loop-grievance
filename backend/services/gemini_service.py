"""Google Gemini API service using the official google-genai SDK.

Uses current recommended models:
- Text / structured analysis / chat / vision: gemini-3.5-flash-lite (via Interactions API)
- Text embeddings: gemini-embedding-001 (via Models API)

No mock responses: raises RuntimeError/GeminiUnavailableError if GEMINI_API_KEY is missing.
"""

from __future__ import annotations

import base64
import json
import re
from typing import Any

from config.config import settings


class GeminiUnavailableError(RuntimeError):
    """Raised when the Gemini API key is not configured or the SDK is unavailable."""


def is_gemini_configured() -> bool:
    return bool(settings.GEMINI_API_KEY and settings.GEMINI_API_KEY.strip())


def _get_client():
    if not is_gemini_configured():
        raise GeminiUnavailableError(
            "GEMINI_API_KEY is not configured. Add it to your backend .env file to enable AI features."
        )
    try:
        from google import genai
    except ImportError as exc:
        raise GeminiUnavailableError("google-genai package is not installed.") from exc

    return genai.Client(api_key=settings.GEMINI_API_KEY.strip())


def _fast_generation_config() -> dict[str, str]:
    model = (settings.GEMINI_MODEL or "").lower()
    if "flash-lite" in model or "3.6-flash" in model:
        return {"thinking_level": "minimal"}
    return {"thinking_level": "low"}


def _parse_json_block(text: str) -> dict[str, Any]:
    cleaned = (text or "").strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end != -1 and end > start:
        cleaned = cleaned[start : end + 1]
    return json.loads(cleaned)


def analyze_grievance(
    title: str,
    description: str,
    location_text: str = "",
) -> dict[str, Any]:
    """Classify a grievance, recommend department & priority, and summarise it."""
    client = _get_client()
    prompt = (
        "You are an AI triage assistant for the Close the Loop municipal grievance portal.\n"
        "Analyze the following citizen complaint and respond ONLY with a valid JSON object "
        "having these exact keys:\n"
        '- "suggested_category": one of ["water", "road", "garbage", "streetlight", "drainage", "electricity", "education", "health", "other"]\n'
        '- "suggested_department_code": one of ["pwd", "health", "education", "water", "electricity"]\n'
        '- "suggested_priority": one of ["low", "medium", "high", "critical"]\n'
        '- "summary": concise 1-2 sentence summary (max 240 chars)\n'
        '- "confidence": float between 0.0 and 1.0\n'
        '- "reasoning": brief 1 sentence explanation\n\n'
        f"Title: {title}\n"
        f"Description: {description}\n"
        f"Location: {location_text or 'Not specified'}\n"
    )
    interaction = client.interactions.create(
        model=settings.GEMINI_MODEL,
        input=prompt,
        generation_config=_fast_generation_config(),
        store=False,
    )
    raw = interaction.output_text or ""
    parsed = _parse_json_block(raw)
    return {
        "suggested_category": str(parsed.get("suggested_category", "other")).lower(),
        "suggested_department_code": str(parsed.get("suggested_department_code", "pwd")).lower(),
        "suggested_priority": str(parsed.get("suggested_priority", "medium")).lower(),
        "summary": str(parsed.get("summary", ""))[:300],
        "confidence": float(parsed.get("confidence", 0.5)),
        "reasoning": str(parsed.get("reasoning", ""))[:400],
        "model": settings.GEMINI_MODEL,
    }


def embed_text(text: str) -> list[float]:
    """Generate a dense embedding vector for semantic search and duplicate detection."""
    client = _get_client()
    resp = client.models.embed_content(
        model=settings.GEMINI_EMBEDDING_MODEL,
        contents=(text or "").strip(),
    )
    if getattr(resp, "embeddings", None) and len(resp.embeddings) > 0:
        return [float(x) for x in resp.embeddings[0].values]
    raise RuntimeError("Gemini embedding response did not contain vector values.")


def citizen_chat(
    message: str,
    context_summary: str = "",
) -> dict[str, Any]:
    """Grounded AI assistant answering citizen questions about grievances and SLA."""
    client = _get_client()
    system = (
        "You are the official Close the Loop Citizen Assistant. "
        "Help citizens understand how to file a grievance, track their tracking ID (#CLT-YYYY-NNNN), "
        "confirm resolution (Yes closes, No reopens with optional photo proof), and understand SLA timelines. "
        "Be concise, accurate, and never invent tracking statuses or fake officer names."
    )
    combined = system + (f"\n\nUser Context:\n{context_summary}" if context_summary else "") + f"\n\nCitizen Question: {message}"
    interaction = client.interactions.create(
        model=settings.GEMINI_MODEL,
        input=combined,
        generation_config=_fast_generation_config(),
        store=False,
    )
    return {
        "reply": (interaction.output_text or "").strip(),
        "model": settings.GEMINI_MODEL,
    }


def review_evidence_image(
    image_bytes: bytes,
    mime_type: str,
    grievance_title: str,
    evidence_type: str,
) -> dict[str, Any]:
    """AI-assisted multimodal review of uploaded grievance evidence photos."""
    client = _get_client()
    b64 = base64.b64encode(image_bytes).decode("utf-8")
    prompt = (
        "Inspect this municipal grievance evidence photo.\n"
        f"Grievance: {grievance_title}\n"
        f"Evidence type: {evidence_type} (before = issue reported, after = officer fix proof, "
        "citizen_yes = citizen resolved confirmation, citizen_no = citizen reopen proof).\n"
        "Respond ONLY with a valid JSON object:\n"
        '- "verified": boolean (true if photo appears relevant and genuine for civic evidence)\n'
        '- "confidence": float 0.0 to 1.0\n'
        '- "notes": concise 1-2 sentence assessment\n'
    )
    interaction = client.interactions.create(
        model=settings.GEMINI_MODEL,
        input=[
            {"type": "text", "text": prompt},
            {"type": "image", "data": b64, "mime_type": mime_type or "image/jpeg"},
        ],
        generation_config=_fast_generation_config(),
        store=False,
    )
    parsed = _parse_json_block(interaction.output_text or "")
    return {
        "verified": bool(parsed.get("verified", False)),
        "confidence": float(parsed.get("confidence", 0.5)),
        "notes": str(parsed.get("notes", ""))[:500],
        "model": settings.GEMINI_MODEL,
    }
