from datetime import datetime, timezone
from pathlib import Path
from threading import Lock
from copy import deepcopy
import json
import math
import logging
import os
import tempfile
import time

import httpx


LOGGER = logging.getLogger(__name__)

WEATHER_URL = "https://api.open-meteo.com/v1/forecast"

LATITUDE = 14.64456
LONGITUDE = 121.06284
TIMEZONE = "Asia/Manila"

CACHE_TTL = 1800
MIN_REFRESH_INTERVAL = 60
MAX_STALE_AGE = 86400

CACHE_FILE = (
    Path(os.environ.get("LOCALAPPDATA", tempfile.gettempdir()))
    / "HealthPredict"
    / "weather_cache.json"
)

LOCK = Lock()

_cache = None
_last_attempt = None
_last_failed = False


def _number(value, minimum=None, maximum=None):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("Invalid weather measurement.")

    if not math.isfinite(value):
        raise ValueError("Non-finite weather measurement.")

    if minimum is not None and value < minimum:
        raise ValueError("Weather measurement below minimum.")

    if maximum is not None and value > maximum:
        raise ValueError("Weather measurement above maximum.")

    return value


def _fetch_weather():
    params = {
        "latitude": LATITUDE,
        "longitude": LONGITUDE,
        "timezone": TIMEZONE,
        "forecast_days": 7,
        "temperature_unit": "celsius",
        "wind_speed_unit": "kmh",
        "precipitation_unit": "mm",
        "current": (
            "temperature_2m,"
            "relative_humidity_2m,"
            "precipitation,"
            "wind_speed_10m,"
            "weather_code"
        ),
        "daily": (
            "weather_code,"
            "temperature_2m_max,"
            "temperature_2m_min,"
            "precipitation_sum,"
            "precipitation_probability_max"
        ),
    }

    response = httpx.get(
        WEATHER_URL,
        params=params,
        timeout=10.0,
    )

    response.raise_for_status()

    raw = response.json()

    if raw.get("timezone") != TIMEZONE:
        raise ValueError("Unexpected weather timezone.")

    current = raw["current"]
    daily = raw["daily"]

    dates = daily["time"]

    if len(dates) != 7:
        raise ValueError("Incomplete daily forecast.")

    datetime.fromisoformat(current["time"])

    if len(set(dates)) != 7:
        raise ValueError("Duplicate forecast dates.")

    forecast = []

    for i, day in enumerate(dates):
        datetime.strptime(day, "%Y-%m-%d")

        high = _number(daily["temperature_2m_max"][i])
        low = _number(daily["temperature_2m_min"][i])

        if high < low:
            raise ValueError("Invalid temperature range.")

        forecast.append({
            "date": day,
            "weather_code": _number(
                daily["weather_code"][i], 0, 99
            ),
            "temperature_max": high,
            "temperature_min": low,
            "precipitation": _number(
                daily["precipitation_sum"][i], 0
            ),
            "rain_probability": _number(
                daily["precipitation_probability_max"][i],
                0,
                100,
            ),
        })

    return {
        "source": "Open-Meteo Forecast API",
        "source_url": "https://open-meteo.com/",
        "location": "Barangay Krus na Ligas, Quezon City",
        "latitude": LATITUDE,
        "longitude": LONGITUDE,
        "timezone": TIMEZONE,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "current": {
            "time": current["time"],
            "temperature": _number(
                current["temperature_2m"]
            ),
            "humidity": _number(
                current["relative_humidity_2m"], 0, 100
            ),
            "precipitation": _number(
                current["precipitation"], 0
            ),
            "wind_speed": _number(
                current["wind_speed_10m"], 0
            ),
            "weather_code": _number(
                current["weather_code"], 0, 99
            ),
            "interval_seconds": current.get("interval"),
        },
        "forecast": forecast,
        "refresh_interval_seconds": CACHE_TTL,
        "used_in_disease_classification": False,
        "used_in_disease_forecasting": False,
        "notice": (
            "Model-based weather estimates for the barangay "
            "reference area, not on-site sensor measurements. "
            "Weather conditions do not confirm disease outbreaks."
        ),
    }


def _save_cache(data):
    temp_path = None

    try:
        CACHE_FILE.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=CACHE_FILE.parent,
            delete=False,
        ) as file:
            temp_path = Path(file.name)
            json.dump(data, file, allow_nan=False)

        os.replace(temp_path, CACHE_FILE)

    except OSError:
        LOGGER.warning("Unable to save weather cache.")

    finally:
        if temp_path is not None:
            try:
                temp_path.unlink(missing_ok=True)
            except OSError:
                pass


def _load_cache():
    try:
        data = json.loads(
            CACHE_FILE.read_text(encoding="utf-8")
        )

        if data.get("source") != "Open-Meteo Forecast API":
            return None

        if data.get("latitude") != LATITUDE:
            return None

        if data.get("longitude") != LONGITUDE:
            return None

        if data.get("timezone") != TIMEZONE:
            return None

        if len(data["forecast"]) != 7:
            return None

        for key in (
            "temperature",
            "humidity",
            "precipitation",
            "wind_speed",
            "weather_code",
        ):
            _number(data["current"][key])

        _cache_age(data)

        return data

    except (
        OSError,
        ValueError,
        TypeError,
        KeyError,
    ):
        return None


def _cache_age(data):
    fetched = datetime.fromisoformat(data["fetched_at"])

    return max(
        0,
        (
            datetime.now(timezone.utc) - fetched
        ).total_seconds(),
    )


def _result(data, status):
    result = deepcopy(data)

    age = int(_cache_age(data))

    result["status"] = status
    result["cache_age_seconds"] = age

    result["stale"] = (
        status == "OFFLINE_CACHE"
        or age >= CACHE_TTL
    )

    return result


def _fallback():
    if (
        _cache is not None
        and _cache_age(_cache) <= MAX_STALE_AGE
    ):
        return _result(_cache, "OFFLINE_CACHE")

    raise RuntimeError(
        "Weather data unavailable. "
        "No recent cached weather data is available."
    )


def get_live_weather(force_refresh=False):
    global _cache, _last_attempt, _last_failed

    with LOCK:
        if _cache is None:
            _cache = _load_cache()

        now = time.monotonic()

        if (
            _last_attempt is not None
            and now - _last_attempt < MIN_REFRESH_INTERVAL
        ):
            if _last_failed:
                return _fallback()

            if _cache is not None:
                return _result(_cache, "CACHED")

        if (
            not force_refresh
            and not _last_failed
            and _cache is not None
            and _cache_age(_cache) < CACHE_TTL
        ):
            return _result(_cache, "CACHED")

        _last_attempt = now

        try:
            data = _fetch_weather()

            _cache = data
            _last_failed = False

            _save_cache(data)

            return _result(data, "LIVE")

        except (
            httpx.HTTPError,
            ValueError,
            TypeError,
            KeyError,
            IndexError,
        ):
            _last_failed = True

            LOGGER.warning(
                "Weather API unavailable or invalid response."
            )

            return _fallback()
