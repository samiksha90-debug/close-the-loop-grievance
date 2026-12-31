"""OpenStreetMap Nominatim geocoding and reverse-geocoding service."""

from __future__ import annotations

from typing import Any

import httpx

from config.config import settings


def geocode_address(query: str) -> dict[str, Any] | None:
    """Resolve free-text address into lat/lon/display_name via OpenStreetMap Nominatim."""
    q = (query or "").strip()
    if not q:
        return None
    url = f"{settings.OSM_NOMINATIM_URL.rstrip('/')}/search"
    headers = {"User-Agent": settings.OSM_USER_AGENT}
    params = {"q": q, "format": "jsonv2", "addressdetails": 1, "limit": 1}
    try:
        with httpx.Client(timeout=settings.OSM_TIMEOUT_SECONDS) as client:
            resp = client.get(url, params=params, headers=headers)
            resp.raise_for_status()
            data = resp.json()
    except Exception:
        return None

    if not isinstance(data, list) or not data:
        return None
    top = data[0]
    address = top.get("address") or {}
    ward_hint = (
        address.get("suburb")
        or address.get("neighbourhood")
        or address.get("city_district")
        or address.get("county")
        or ""
    )
    return {
        "latitude": float(top["lat"]),
        "longitude": float(top["lon"]),
        "display_name": str(top.get("display_name", q)),
        "ward_hint": str(ward_hint),
        "source": "openstreetmap_nominatim",
    }


def reverse_geocode(latitude: float, longitude: float) -> dict[str, Any] | None:
    """Resolve latitude/longitude into a readable address and ward hint via OSM."""
    url = f"{settings.OSM_NOMINATIM_URL.rstrip('/')}/reverse"
    headers = {"User-Agent": settings.OSM_USER_AGENT}
    params = {"lat": latitude, "lon": longitude, "format": "jsonv2", "addressdetails": 1}
    try:
        with httpx.Client(timeout=settings.OSM_TIMEOUT_SECONDS) as client:
            resp = client.get(url, params=params, headers=headers)
            resp.raise_for_status()
            data = resp.json()
    except Exception:
        return None

    if not isinstance(data, dict) or not data.get("display_name"):
        return None
    address = data.get("address") or {}
    ward_hint = (
        address.get("suburb")
        or address.get("neighbourhood")
        or address.get("city_district")
        or address.get("county")
        or ""
    )
    return {
        "latitude": latitude,
        "longitude": longitude,
        "display_name": str(data["display_name"]),
        "ward_hint": str(ward_hint),
        "source": "openstreetmap_nominatim",
    }
