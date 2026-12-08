from datetime import date

import numpy as np
import pytest

from test_environmental_analytics import memory_db

from app.services import environmental_service as env


@pytest.mark.parametrize("code", [
    "DENGUE",
    "ARI",
    "ILI",
    "DIARRHEA_GASTROENTERITIS",
])
def test_filtered_pearson_correlation(memory_db, code):

    db, diseases, cases = memory_db

    db.execute(diseases.insert(), [
        {
            "id": 1,
            "code": code,
            "is_active": True,
            "is_sensitive": False
        }
    ])

    expected = {
        "2024-01": 10,
        "2024-02": 25,
        "2024-03": 15,
        "2024-04": 40,
        "2024-05": 30,
        "2024-06": 50,
    }

    fixtures = []

    for month, count in expected.items():

        when = date.fromisoformat(month + "-01")

        fixtures.extend([
            {
                "disease_id": 1,
                "case_date": when,
                "validation_status": "VALIDATED"
            }
            for _ in range(count)
        ])

    # Establish outer record boundaries.
    # These are synthetic testing records only.

    fixtures.extend([
        {
            "disease_id": 1,
            "case_date": date(2023, 12, 31),
            "validation_status": "VALIDATED"
        },
        {
            "disease_id": 1,
            "case_date": date(2025, 1, 1),
            "validation_status": "VALIDATED"
        }
    ])

    db.execute(cases.insert(), fixtures)

    result = env.get_environmental_analytics(
        db,
        code,
        year=2024
    )

    assert result["weather_days"] == 366
    assert result["weather_months"] == 12
    assert result["sample_size"] == 6
    assert result["matched_case_count"] == 170
    assert result["total_reported_cases"] == 170
    assert result["missing_case_months"] == 6

    matched = [
        row
        for row in result["monthly_observations"]
        if row["correlation_eligible"]
    ]

    assert {
        row["month"]: row["cases"]
        for row in matched
    } == expected

    for item in result["correlations"]:

        x = [
            row[item["factor"]]
            for row in matched
        ]

        y = [
            row["cases"]
            for row in matched
        ]

        reference = float(
            np.corrcoef(x, y)[0, 1]
        )

        assert item["coefficient"] == pytest.approx(
            reference,
            abs=1e-6
        )

        assert item["sample_size"] == 6

        print(
            code,
            item["factor"],
            "| System:", item["coefficient"],
            "| NumPy:", round(reference, 6)
        )

    assert result["reporting_completeness_verified"] is False


def test_partial_month_exclusion(memory_db):

    db, diseases, cases = memory_db

    db.execute(diseases.insert(), [
        {
            "id": 1,
            "code": "DENGUE",
            "is_active": True,
            "is_sensitive": False
        }
    ])

    db.execute(cases.insert(), [
        {
            "disease_id": 1,
            "case_date": when,
            "validation_status": "VALIDATED"
        }
        for when in [
            date(2024, 1, 1),
            date(2024, 2, 20),
            date(2024, 3, 5),
            date(2024, 4, 1)
        ]
    ])

    result = env.get_environmental_analytics(
        db,
        "DENGUE",
        start_date=date(2024, 2, 15),
        end_date=date(2024, 3, 10)
    )

    assert result["weather_days"] == 25
    assert result["total_reported_cases"] == 2
    assert result["sample_size"] == 0
    assert result["excluded_correlation_months"] == 2

    assert all(
        row["coefficient"] is None
        for row in result["correlations"]
    )


def test_missing_historical_records(memory_db):

    db, _, _ = memory_db

    result = env.get_environmental_analytics(
        db,
        "DENGUE",
        year=2021
    )

    assert result["weather_days"] == 365
    assert result["sample_size"] == 0

    assert all(
        row["cases"] is None
        for row in result["monthly_observations"]
    )

    assert all(
        row["coefficient"] is None
        for row in result["correlations"]
    )
