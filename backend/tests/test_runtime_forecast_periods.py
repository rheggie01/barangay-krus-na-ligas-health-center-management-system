from datetime import date
from types import SimpleNamespace

import pandas as pd

from app.ml.services import runtime_forecast_data as runtime


def test_current_and_latest_completed_week_exclude_open_week(monkeypatch):
    monkeypatch.setattr(runtime, "local_today", lambda: date(2026, 9, 6))

    assert runtime.current_week_start() == date(2026, 8, 31)
    assert runtime.latest_completed_week_start() == date(2026, 8, 24)








def test_dynamic_disease_series_requests_only_through_latest_completed_week(monkeypatch):
    baseline = pd.DataFrame(
        {
            "week_start": [pd.Timestamp("2025-12-29")],
            "disease_label": ["DENGUE"],
            "validated_case_count": [3.0],
        }
    )
    completed_week = date(2026, 1, 12)
    captured = {}

    monkeypatch.setattr(
        runtime,
        "latest_completed_week_start",
        lambda: completed_week,
    )
    monkeypatch.setattr(
        runtime,
        "get_consultation_coverage_start",
        lambda _db: date(2026, 1, 1),
    )

    def fake_counts(_db, *, disease_code, start_week, end_week):
        captured["disease_code"] = disease_code
        captured["start_week"] = start_week
        captured["end_week"] = end_week
        return {completed_week: 2}

    monkeypatch.setattr(runtime, "get_validated_disease_week_counts", fake_counts)

    series, metadata = runtime.build_dynamic_disease_series(
        object(),
        baseline_frame=baseline,
        disease_code="DENGUE",
    )

    assert captured["end_week"] == completed_week
    assert series.index[-1].date() == completed_week
    assert metadata["latest_completed_period"] == completed_week.isoformat()
    assert captured["start_week"] == date(2026, 1, 5)
    assert captured["disease_code"] == "DENGUE"
    assert metadata["freshness_status"] == "COVERAGE_UNVERIFIED"
    assert metadata["latest_live_covered_period"] is None
    assert metadata["live_periods_used"] == 1
    assert metadata["missing_bridge_periods"] == 1
    assert pd.isna(series.loc["2026-01-05"])
    assert series.loc["2026-01-12"] == 2.0





def test_weekly_forecast_handles_year_boundary(monkeypatch):
    monkeypatch.setattr(
        runtime,
        "local_today",
        lambda: date(2027, 1, 1)
    )

    assert runtime.current_week_start() == date(2026, 12, 28)
    assert runtime.latest_completed_week_start() == date(2026, 12, 21)


def test_weekly_forecast_excludes_new_monday(monkeypatch):
    monkeypatch.setattr(
        runtime,
        "local_today",
        lambda: date(2026, 12, 7)
    )

    assert runtime.current_week_start() == date(2026, 12, 7)
    assert runtime.latest_completed_week_start() == date(2026, 11, 30)
