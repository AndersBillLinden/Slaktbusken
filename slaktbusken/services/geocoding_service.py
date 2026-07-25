"""Geocoding via OpenStreetMap's Nominatim service.

Nominatim is free of charge and requires no API key, but its usage policy
must be respected: at most one request per second, an identifying
``User-Agent`` header, results cached rather than re-queried, and no bulk or
as-you-type geocoding. This module therefore performs a single request per
explicit user search and sends a descriptive User-Agent.

See: https://operations.osmfoundation.org/policies/nominatim/
"""

from __future__ import annotations

import json
import urllib.parse
import urllib.request
from dataclasses import dataclass

_NOMINATIM_SEARCH_URL = "https://nominatim.openstreetmap.org/search"

# Nominatim's policy requires a valid User-Agent that identifies the
# application and a way to contact whoever runs it.
_USER_AGENT = (
    "Slaktbusken/0.2.0 (genealogy desktop application; "
    "contact: purist.coder@gmail.com)"
)


@dataclass
class GeocodeResult:
    """A single geocoding candidate returned by Nominatim."""

    display_name: str
    latitude: float
    longitude: float


class GeocodingError(Exception):
    """Raised when a geocoding request fails (network or parse error)."""


def geocode(query: str, *, limit: int = 8, timeout: float = 10.0) -> list[GeocodeResult]:
    """Look up coordinates for a free-text place query via Nominatim.

    Args:
        query: The place to search for, e.g. "Ljusdal socken".
        limit: Maximum number of candidates to return (Nominatim caps this).
        timeout: Socket timeout in seconds.

    Returns:
        A list of GeocodeResult candidates, best match first. Empty if the
        query is blank or nothing matched.

    Raises:
        GeocodingError: If the request could not be completed or parsed.
    """
    query = (query or "").strip()
    if not query:
        return []

    params = urllib.parse.urlencode(
        {
            "q": query,
            "format": "jsonv2",
            "limit": max(1, limit),
            "addressdetails": 0,
        }
    )
    url = f"{_NOMINATIM_SEARCH_URL}?{params}"
    request = urllib.request.Request(
        url,
        headers={"User-Agent": _USER_AGENT, "Accept": "application/json"},
    )

    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read().decode("utf-8")
    except Exception as exc:  # urllib raises many error types; treat all as failure
        raise GeocodingError(f"Sökningen misslyckades: {exc}") from exc

    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise GeocodingError("Ogiltigt svar från geokodningstjänsten.") from exc

    results: list[GeocodeResult] = []
    for item in payload:
        try:
            results.append(
                GeocodeResult(
                    display_name=str(item["display_name"]),
                    latitude=float(item["lat"]),
                    longitude=float(item["lon"]),
                )
            )
        except (KeyError, TypeError, ValueError):
            continue  # Skip malformed entries rather than failing the whole search
    return results
