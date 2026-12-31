"""Ward and location normalization helpers for grievance routing."""

from __future__ import annotations

import re


def normalize_ward(ward: str | None, location_text: str = "") -> str:
    """Extract and normalize a ward identifier from ward or free-text location."""
    if ward and ward.strip():
        return ward.strip()

    match = re.search(r"\bward\s*[-#:]?\s*(\d+[a-zA-Z]?)\b", location_text or "", re.IGNORECASE)
    if match:
        return f"Ward {match.group(1).upper()}"
    return ""


def resolve_zone(ward: str | None) -> str:
    """Map a normalized ward label to a broad municipal zone."""
    if not ward:
        return "Central Zone"
    match = re.search(r"(\d+)", ward)
    if not match:
        return "Central Zone"
    num = int(match.group(1))
    if num <= 5:
        return "North Zone"
    if num <= 10:
        return "Central Zone"
    if num <= 15:
        return "South Zone"
    return "East Zone"
