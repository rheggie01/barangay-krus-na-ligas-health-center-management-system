"""Environmental analytics regression tests.

All case records are synthetic and confined to an in-memory SQLite database.
The packaged monthly weather CSV is read only. No MySQL connection is used.
The SQLite tables intentionally include only fields needed by the service.
"""
from datetime import date
import calendar
import csv
import math
import statistics

import numpy as np
import pytest
from sqlalchemy import Boolean, Column, Date, Integer, MetaData, String, Table, create_engine
from sqlalchemy.orm import Session

from app.models.disease import Disease
from app.models.disease_case import DiseaseCase
from app.services import environmental_service as env


@pytest.fixture
def memory_db():
    engine = create_engine("sqlite+pysqlite:///:memory:")
    metadata = MetaData()
    diseases = Table(
        Disease.__table__.name, metadata,
        Column("id", Integer, primary_key=True),
        Column("code", String(100)),
        Column("is_active", Boolean),
        Column("is_sensitive", Boolean),
        schema=Disease.__table__.schema,
    )
    cases = Table(
        DiseaseCase.__table__.name, metadata,
        Column("id", Integer, primary_key=True),
        Column("disease_id", Integer),
        Column("case_date", Date),
        Column("validation_status", String(30)),
        schema=DiseaseCase.__table__.schema,
    )
    metadata.create_all(engine)
    try:
        with Session(engine) as db:
            yield db, diseases, cases
            db.rollback()
    finally:
        engine.dispose()


@pytest.fixture
def weather_rows():
    with env.DATA_FILE.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    months = [
        f"{year:04d}-{month:02d}"
        for year in range(2023, 2027)
        for month in range(1, 13)
        if "2023-11" <= f"{year:04d}-{month:02d}" <= "2026-09"
    ]
    selected = [
        row for row in rows
        if row["month"] in months
        and row["complete_month"].lower() == "true"
        and int(row["observed_days"]) == calendar.monthrange(
            *map(int, row["month"].split("-"))
        )[1]
    ]
    assert sorted(row["month"] for row in selected) == months
    for row in selected:
        temp = float(row["avg_temperature"])
        rain = float(row["total_rainfall"])
        humidity = float(row["avg_humidity"])
        assert all(math.isfinite(v) for v in (temp, rain, humidity))
        assert rain >= 0 and 0 <= humidity <= 100
    return {row["month"]: row for row in selected}


@pytest.mark.parametrize("x,y,expected", [
    ([1, 2, 3, 4], [2, 4, 6, 8], 1.0),
    ([1, 2, 3, 4], [8, 6, 4, 2], -1.0),
    ([-1, 0, 1], [1, -2, 1], 0.0),
    ([1, 2], [4, 5], None),
    ([1, 1, 1], [1, 2, 3], None),
    ([1, 2, 3], [1, 2], None),
    ([], [], None),
    ([1, 2, 3], [5, 5, 5], None),
])
def test_pearson_known_values(x, y, expected):
    result = env.pearson_correlation(x, y)
    if expected is None:
        assert result is None
    else:
        assert result == pytest.approx(expected, abs=1e-6)


def test_weather_totals_and_empty_records(memory_db, weather_rows):
    db, _, _ = memory_db
    result = env.get_environmental_analytics(db, "DENGUE")
    rows = list(weather_rows.values())
    assert result["weather_months"] == 35
    assert result["sample_size"] == 0
    assert result["missing_case_months"] == 35
    assert result["total_reported_cases"] == 0
    assert result["average_temperature"] == round(statistics.mean(float(r["avg_temperature"]) for r in rows), 2)
    assert result["average_humidity"] == round(statistics.mean(float(r["avg_humidity"]) for r in rows), 2)
    assert result["total_rainfall"] == round(sum(float(r["total_rainfall"]) for r in rows), 2)
    assert all(r["cases"] is None for r in result["monthly_observations"])
    assert all(r["coefficient"] is None for r in result["correlations"])
    assert result["strongest_correlation"] is None
    assert result["peak_case_month"] is None
    assert result["reporting_completeness_verified"] is False
    assert result["used_in_forecast_model"] is False
    print("WEATHER SUMMARY:", result["average_temperature"],
          result["total_rainfall"], result["average_humidity"])


@pytest.mark.parametrize("code", [
    "DENGUE", "ARI", "ILI", "DIARRHEA_GASTROENTERITIS"
])
def test_monthly_matching_and_correlation(memory_db, weather_rows, code):
    db, diseases, cases = memory_db
    other = "ARI" if code == "DENGUE" else "DENGUE"
    db.execute(diseases.insert(), [
        {"id": 1, "code": code, "is_active": True, "is_sensitive": False},
        {"id": 2, "code": other, "is_active": True, "is_sensitive": False},
    ])
    expected = {"2023-11": 2, "2024-02": 5, "2025-06": 3, "2026-09": 8}
    fixtures = []
    for month, count in expected.items():
        # Last calendar day includes the leap-day and final-period boundary.
        year, m = map(int, month.split("-"))
        when = date(year, m, calendar.monthrange(year, m)[1])
        fixtures.extend({"disease_id": 1, "case_date": when,
                         "validation_status": "VALIDATED"} for _ in range(count))
    for disease_id, when, status in [
        (1, date(2024, 2, 1), "PENDING"),
        (1, date(2024, 2, 1), "REJECTED"),
        (2, date(2024, 2, 1), "VALIDATED"),
        (1, date(2023, 10, 31), "VALIDATED"),
        (1, date(2026, 10, 1), "VALIDATED"),
    ]:
        fixtures.append({"disease_id": disease_id, "case_date": when,
                         "validation_status": status})
    db.execute(cases.insert(), fixtures)
    result = env.get_environmental_analytics(db, code)
    assert result["disease_code"] == code
    assert result["sample_size"] == 4
    assert result["missing_case_months"] == 31
    assert result["total_reported_cases"] == 18
    assert {r["month"]: r["cases"] for r in result["monthly_observations"]} == {
        month: expected.get(month) for month in weather_rows
    }
    coeffs = {}
    for item in result["correlations"]:
        factor = item["factor"]
        x = np.array([float(weather_rows[m][factor]) for m in expected])
        y = np.array(list(expected.values()), dtype=float)
        r = None if np.ptp(x) == 0 else round(float(np.corrcoef(x, y)[0, 1]), 6)
        assert item["sample_size"] == 4
        if r is None:
            assert item["coefficient"] is None
        else:
            assert item["coefficient"] == pytest.approx(r, abs=1e-6)
            coeffs[factor] = item["coefficient"]
    assert coeffs
    assert abs(result["strongest_correlation"]["coefficient"]) == max(map(abs, coeffs.values()))
    assert result["peak_case_month"]["month"] == "2026-09"
    assert result["peak_case_month"]["cases"] == 8
    assert result["reporting_completeness_verified"] is False
    print("SYNTHETIC MATCH TEST:", code, coeffs)


@pytest.mark.parametrize("active,sensitive", [(False, False), (True, True)])
def test_inactive_or_sensitive_cases_excluded(memory_db, active, sensitive):
    db, diseases, cases = memory_db
    db.execute(diseases.insert(), [
        {"id": 1, "code": "DENGUE", "is_active": active, "is_sensitive": sensitive}
    ])
    db.execute(cases.insert(), [
        {"disease_id": 1, "case_date": date(2024, 2, 1),
         "validation_status": "VALIDATED"}
    ])
    result = env.get_environmental_analytics(db, "DENGUE")
    assert result["total_reported_cases"] == 0
    assert result["sample_size"] == 0
    assert all(r["coefficient"] is None for r in result["correlations"])


def test_unsupported_disease_rejected(memory_db):
    db, _, _ = memory_db
    with pytest.raises(ValueError, match="Unsupported target disease"):
        env.get_environmental_analytics(db, "UNSUPPORTED_TEST_CODE")
