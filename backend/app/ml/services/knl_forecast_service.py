from pathlib import Path
from datetime import datetime, date, timedelta
from zoneinfo import ZoneInfo
import json

from app.services.disease_code_mapping import (
    canonical_disease_code
)

REPORT_FILE = (
    Path(__file__).resolve().parents[1]
    / "artifacts"
    / "knl_forecasting"
    / "knl_forecast_report.json"
)


def get_knl_forecast_report():

    with REPORT_FILE.open(
        encoding="utf-8"
    ) as file:
        report = json.load(file)

    today = datetime.now(
        ZoneInfo("Asia/Manila")
    ).date()

    current_week = (
        today - timedelta(
            days=today.weekday()
        )
    )

    forecast_week = date.fromisoformat(
        report["forecast_week"]
    )

    stale = forecast_week < current_week

    report["current_week"] = (
        current_week.isoformat()
    )

    report["freshness_status"] = (
        "HISTORICAL_DEVELOPMENT_FORECAST"
        if stale
        else "DEVELOPMENT_FORECAST"
    )

    report["operational_forecast_available"] = False

    report["automatic_refresh"] = False

    report["notice"] = (
        "This is a development forecast generated "
        "from a fixed historical system-record dataset. "
        "Disease record provenance and reporting "
        "completeness are not verified. "
        "The weather-enhanced model was evaluated "
        "retrospectively. This is not an operational "
        "or clinically validated public health forecast."
    )

    return report


def get_knl_disease_forecast(disease_code):

    code = canonical_disease_code(
        disease_code
    )

    report = get_knl_forecast_report()

    if code not in report["diseases"]:
        raise ValueError(
            "Unsupported forecasting disease."
        )

    return report["diseases"][code]
