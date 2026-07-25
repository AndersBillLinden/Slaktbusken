"""Tests for the Nominatim geocoding service.

Network access is fully mocked so these tests never contact the real
OpenStreetMap servers.
"""

from __future__ import annotations

import io
import json
from unittest import mock

import pytest

from slaktbusken.services.geocoding_service import (
    GeocodingError,
    GeocodeResult,
    geocode,
)


class _FakeResponse(io.BytesIO):
    """Minimal context-manager wrapper mimicking urlopen's return value."""

    def __enter__(self) -> "_FakeResponse":
        return self

    def __exit__(self, *args) -> bool:
        return False


def _fake_urlopen(payload: list) -> mock._patch:
    body = json.dumps(payload).encode("utf-8")
    return mock.patch(
        "urllib.request.urlopen", return_value=_FakeResponse(body)
    )


def test_geocode_parses_results() -> None:
    payload = [
        {"display_name": "Ljusdal, Gävleborg, Sverige", "lat": "61.8299", "lon": "16.0879"},
        {"display_name": "Ljusdals kommun", "lat": "61.75", "lon": "16.10"},
    ]
    with _fake_urlopen(payload):
        results = geocode("Ljusdal")

    assert len(results) == 2
    assert isinstance(results[0], GeocodeResult)
    assert results[0].display_name == "Ljusdal, Gävleborg, Sverige"
    assert results[0].latitude == pytest.approx(61.8299)
    assert results[0].longitude == pytest.approx(16.0879)


def test_geocode_skips_malformed_entries() -> None:
    payload = [
        {"display_name": "Good", "lat": "10.0", "lon": "20.0"},
        {"display_name": "Missing coords"},
        {"display_name": "Bad number", "lat": "abc", "lon": "20.0"},
    ]
    with _fake_urlopen(payload):
        results = geocode("whatever")

    assert len(results) == 1
    assert results[0].display_name == "Good"


def test_geocode_blank_query_returns_empty_without_request() -> None:
    with mock.patch("urllib.request.urlopen") as urlopen:
        assert geocode("   ") == []
        urlopen.assert_not_called()


def test_geocode_network_error_raises_geocoding_error() -> None:
    with mock.patch("urllib.request.urlopen", side_effect=OSError("no network")):
        with pytest.raises(GeocodingError):
            geocode("Ljusdal")


def test_geocode_invalid_json_raises_geocoding_error() -> None:
    with mock.patch(
        "urllib.request.urlopen", return_value=_FakeResponse(b"not json")
    ):
        with pytest.raises(GeocodingError):
            geocode("Ljusdal")


def test_geocode_sends_identifying_user_agent() -> None:
    captured = {}

    def _capture(request, timeout=None):
        captured["user_agent"] = request.get_header("User-agent")
        return _FakeResponse(b"[]")

    with mock.patch("urllib.request.urlopen", side_effect=_capture):
        geocode("Ljusdal")

    assert captured["user_agent"]
    assert "Slaktbusken" in captured["user_agent"]
