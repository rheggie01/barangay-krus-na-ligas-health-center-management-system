from datetime import datetime, timezone, timedelta
from copy import deepcopy

import httpx
import pytest

from app.services import live_weather_service as weather


@pytest.fixture(autouse=True)
def isolated_cache(monkeypatch, tmp_path):
    monkeypatch.setattr(
        weather,
        "CACHE_FILE",
        tmp_path / "weather_cache.json"
    )

    monkeypatch.setattr(weather, "_cache", None)
    monkeypatch.setattr(weather, "_last_attempt", None)
    monkeypatch.setattr(weather, "_last_failed", False)


@pytest.fixture
def sample_weather():
    today = datetime.now(
        timezone(timedelta(hours=8))
    ).date()

    return {
        "source": "Open-Meteo Forecast API",
        "source_url": "https://open-meteo.com/",
        "location": "Barangay Krus na Ligas, Quezon City",
        "latitude": weather.LATITUDE,
        "longitude": weather.LONGITUDE,
        "timezone": weather.TIMEZONE,
        "fetched_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "current": {
            "time": f"{today}T12:00",
            "temperature": 30.0,
            "humidity": 75,
            "precipitation": 0.5,
            "wind_speed": 5.0,
            "weather_code": 2,
            "interval_seconds": 900,
        },
        "forecast": [
            {
                "date": (
                    today + timedelta(days=i)
                ).isoformat(),
                "weather_code": 2,
                "temperature_max": 34,
                "temperature_min": 25,
                "precipitation": 1.0,
                "rain_probability": 30,
            }
            for i in range(7)
        ],
        "refresh_interval_seconds": 1800,
        "used_in_disease_classification": False,
        "used_in_disease_forecasting": False,
        "notice": "Synthetic test fixture only.",
    }


def unavailable():
    raise httpx.ConnectError(
        "Simulated upstream connection failure."
    )


def test_successful_retrieval(monkeypatch, sample_weather):
    monkeypatch.setattr(
        weather,
        "_fetch_weather",
        lambda: deepcopy(sample_weather)
    )

    result = weather.get_live_weather()

    assert result["status"] == "LIVE"
    assert result["stale"] is False
    assert len(result["forecast"]) == 7
    assert weather.CACHE_FILE.exists()


def test_cache_reuse(monkeypatch, sample_weather):
    calls = []

    def fetch():
        calls.append(1)
        return deepcopy(sample_weather)

    monkeypatch.setattr(weather, "_fetch_weather", fetch)

    first = weather.get_live_weather()
    second = weather.get_live_weather()

    assert len(calls) == 1
    assert second["status"] == "CACHED"
    assert first["fetched_at"] == second["fetched_at"]


def test_manual_refresh_rate_limit(
    monkeypatch, sample_weather
):
    calls = []

    def fetch():
        calls.append(1)
        return deepcopy(sample_weather)

    monkeypatch.setattr(weather, "_fetch_weather", fetch)

    weather.get_live_weather(force_refresh=True)
    weather.get_live_weather(force_refresh=True)

    assert len(calls) == 1


def test_manual_refresh_after_cooldown(
    monkeypatch, sample_weather
):
    calls = []

    def fetch():
        calls.append(1)
        return deepcopy(sample_weather)

    monkeypatch.setattr(weather, "_fetch_weather", fetch)

    weather.get_live_weather()

    monkeypatch.setattr(
        weather,
        "_last_attempt",
        weather.time.monotonic() - 61
    )

    result = weather.get_live_weather(
        force_refresh=True
    )

    assert len(calls) == 2
    assert result["status"] == "LIVE"


def test_offline_fallback(monkeypatch, sample_weather):
    monkeypatch.setattr(weather, "_cache", sample_weather)
    monkeypatch.setattr(weather, "_fetch_weather", unavailable)

    result = weather.get_live_weather(
        force_refresh=True
    )

    assert result["status"] == "OFFLINE_CACHE"
    assert result["stale"] is True
    assert result["current"] == sample_weather["current"]


def test_offline_without_cache(monkeypatch):
    monkeypatch.setattr(weather, "_fetch_weather", unavailable)

    with pytest.raises(RuntimeError):
        weather.get_live_weather()


def test_expired_cache_rejected(
    monkeypatch, sample_weather
):
    sample_weather["fetched_at"] = (
        datetime.now(timezone.utc)
        - timedelta(hours=25)
    ).isoformat()

    monkeypatch.setattr(weather, "_cache", sample_weather)
    monkeypatch.setattr(weather, "_fetch_weather", unavailable)

    with pytest.raises(RuntimeError):
        weather.get_live_weather(force_refresh=True)


def test_persistent_cache_after_restart(
    monkeypatch, sample_weather
):
    weather._save_cache(sample_weather)

    monkeypatch.setattr(weather, "_cache", None)
    monkeypatch.setattr(weather, "_fetch_weather", unavailable)

    result = weather.get_live_weather(
        force_refresh=True
    )

    assert result["status"] == "OFFLINE_CACHE"
    assert result["current"] == sample_weather["current"]


def test_corrupted_cache(monkeypatch):
    weather.CACHE_FILE.write_text(
        "{invalid-json",
        encoding="utf-8"
    )

    monkeypatch.setattr(weather, "_fetch_weather", unavailable)

    with pytest.raises(RuntimeError):
        weather.get_live_weather()


def test_invalid_upstream_response(monkeypatch):
    def invalid_response():
        raise ValueError("Invalid weather data.")

    monkeypatch.setattr(
        weather,
        "_fetch_weather",
        invalid_response
    )

    with pytest.raises(RuntimeError):
        weather.get_live_weather()


@pytest.mark.parametrize(
    "value,minimum,maximum",
    [
        (101, 0, 100),
        (-1, 0, 100),
        (float("nan"), None, None),
        (float("inf"), None, None),
        ("30", None, None),
        (True, None, None),
    ]
)
def test_invalid_measurements(
    value, minimum, maximum
):
    with pytest.raises(ValueError):
        weather._number(value, minimum, maximum)


def test_weather_not_connected_to_ml(
    monkeypatch, sample_weather
):
    monkeypatch.setattr(
        weather,
        "_fetch_weather",
        lambda: deepcopy(sample_weather)
    )

    result = weather.get_live_weather()

    assert result["used_in_disease_classification"] is False
    assert result["used_in_disease_forecasting"] is False
