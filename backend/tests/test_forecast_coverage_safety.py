"""Forecast safety regression tests; no real database or model fitting."""
from datetime import date
from types import SimpleNamespace

import pandas as pd
import pytest
from fastapi import HTTPException

from app.api.v1.endpoints import forecasts as endpoint
from app.ml.services import runtime_forecast_data as runtime
from app.ml.services import forecast_service as service
from app.ml.schemas.forecast import RuntimeDataStatus


@pytest.mark.parametrize("counts, expected, status", [
    ({date(2025, 2, 10): 3, date(2025, 2, 24): 2},
     [3.0, None, 2.0, None], "COVERAGE_UNVERIFIED"),
    ({}, [None, None, None, None], "NO_COMPLETED_LIVE_DATA"),
])
def test_unverified_weeks_are_not_zero_filled(monkeypatch, counts, expected, status):
    baseline = pd.DataFrame({
        "disease_label": ["ARI"],
        "week_start": ["2025-02-03"],
        "validated_case_count": [10],
    })
    monkeypatch.setattr(runtime, "latest_completed_week_start",
                        lambda: date(2025, 3, 3))
    monkeypatch.setattr(runtime, "get_consultation_coverage_start",
                        lambda db: date(2025, 2, 10))

    def observed(db, **kwargs):
        assert kwargs["disease_code"] == "ARI"
        assert kwargs["start_week"] == date(2025, 2, 10)
        assert kwargs["end_week"] == date(2025, 3, 3)
        return counts

    monkeypatch.setattr(runtime, "get_validated_disease_week_counts", observed)
    series, meta = runtime.build_dynamic_disease_series(
        None, baseline_frame=baseline, disease_code="ARI"
    )
    tail = [None if pd.isna(v) else float(v) for v in series.iloc[1:]]
    assert tail == expected
    assert meta["freshness_status"] == status
    assert meta["latest_live_covered_period"] is None
    assert meta["live_periods_used"] == sum(v is not None for v in expected)
    assert meta["missing_bridge_periods"] == expected.count(None)

    serialized = RuntimeDataStatus(
        **service._runtime_status(meta, period_label="week")
    )
    assert not serialized.reporting_completeness_verified
    assert not serialized.operational_forecast_available
    assert "Development only" in serialized.message


def test_default_endpoint_blocks_unverified_operational_forecast(monkeypatch):
    monkeypatch.setattr(endpoint, "get_disease_for_forecast_code",
                        lambda *args: SimpleNamespace(is_sensitive=False))

    def must_not_fit(*args):
        pytest.fail("Model fitting must not execute for operational requests")

    monkeypatch.setattr(endpoint, "get_disease_forecast", must_not_fit)
    with pytest.raises(HTTPException) as exc:
        endpoint.get_disease_forecast_detail(
            "ARI", db=None, current_user=SimpleNamespace(roles=[])
        )
    assert exc.value.status_code == 503
    assert "Operational forecast unavailable" in exc.value.detail


def test_explicit_development_request_preserves_legacy_engine(monkeypatch):
    monkeypatch.setattr(endpoint, "get_disease_for_forecast_code",
                        lambda *args: SimpleNamespace(is_sensitive=False))
    expected = {"development_status": "DYNAMIC_RUNTIME_DEVELOPMENT_FORECAST"}
    monkeypatch.setattr(endpoint, "get_disease_forecast", lambda *args: expected)
    result = endpoint.get_disease_forecast_detail(
        "ARI", db=None, current_user=SimpleNamespace(roles=[]),
        development_only=True,
    )
    assert result == expected


@pytest.mark.parametrize("development_only", [False, True])
def test_sensitive_permission_still_applies(monkeypatch, development_only):
    monkeypatch.setattr(endpoint, "get_disease_for_forecast_code",
                        lambda *args: SimpleNamespace(is_sensitive=True))
    with pytest.raises(HTTPException) as exc:
        endpoint.get_disease_forecast_detail(
            "ARI", db=None, current_user=SimpleNamespace(roles=[]),
            development_only=development_only,
        )
    assert exc.value.status_code == 403


def test_unsupported_code_still_returns_404(monkeypatch):
    monkeypatch.setattr(endpoint, "get_disease_for_forecast_code", lambda *args: None)
    with pytest.raises(HTTPException) as exc:
        endpoint.get_disease_forecast_detail(
            "UNSUPPORTED_TEST_CODE", db=None, current_user=SimpleNamespace(roles=[])
        )
    assert exc.value.status_code == 404
