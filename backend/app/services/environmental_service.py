
from pathlib import Path
from datetime import date
from collections import Counter

import csv
import math
import statistics
import calendar
import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.disease import Disease
from app.models.disease_case import DiseaseCase

from app.services.disease_code_mapping import (
    canonical_disease_code,
    database_codes_for,
)

DATA_FOLDER = (
    Path(__file__).resolve().parents[1]
    / "data"
    / "environmental"
)

DATA_FILE = DATA_FOLDER / "knl_weather_monthly.csv"
METADATA_FILE = DATA_FOLDER / "knl_weather_metadata.json"

TARGETS = {
    "DENGUE": "Dengue",
    "ARI": "Acute Respiratory Infection",
    "ILI": "Influenza-like Illness",
    "DIARRHEA_GASTROENTERITIS":
        "Diarrhea / Gastroenteritis",
}

FACTORS = {
    "total_rainfall": "Precipitation",
    "avg_temperature": "Temperature",
    "avg_humidity": "Relative Humidity",
}


def pearson_correlation(x, y):

    if len(x) != len(y) or len(x) < 3:
        return None

    mean_x = statistics.mean(x)
    mean_y = statistics.mean(y)

    dx = [v - mean_x for v in x]
    dy = [v - mean_y for v in y]

    denominator = math.sqrt(
        sum(v * v for v in dx)
        * sum(v * v for v in dy)
    )

    if denominator == 0:
        return None

    result = sum(
        a * b for a, b in zip(dx, dy)
    ) / denominator

    return round(
        max(-1.0, min(1.0, result)),
        6
    )


def _get_legacy_environmental_analytics(
    db: Session,
    disease_code: str = "DENGUE"
):

    disease_code = canonical_disease_code(
        disease_code
    )

    if disease_code not in TARGETS:
        raise ValueError("Unsupported target disease.")

    weather = []

    with DATA_FILE.open(
        encoding="utf-8-sig",
        newline=""
    ) as file:

        for row in csv.DictReader(file):

            if not (
                "2023-11" <= row["month"] <= "2026-09"
            ):
                continue

            year, month = map(
                int, row["month"].split("-")
            )

            days = calendar.monthrange(
                year, month
            )[1]

            if (
                row["complete_month"].lower() != "true"
                or int(row["observed_days"]) != days
            ):
                continue

            weather.append({
                "month": row["month"],
                "avg_temperature":
                    float(row["avg_temperature"]),
                "total_rainfall":
                    float(row["total_rainfall"]),
                "avg_humidity":
                    float(row["avg_humidity"]),
                "observed_days": days,
            })

    weather.sort(key=lambda item: item["month"])

    if len(weather) != 35:
        raise ValueError(
            "Expected 35 complete weather months."
        )

    metadata = json.loads(
        METADATA_FILE.read_text(
            encoding="utf-8-sig"
        )
    )

    start = date(2023, 11, 1)
    end = date(2026, 9, 30)

    statement = (
        select(DiseaseCase.case_date)
        .select_from(DiseaseCase)
        .join(
            Disease,
            Disease.id == DiseaseCase.disease_id
        )
        .where(
            Disease.code.in_(
                database_codes_for(disease_code)
            ),
            Disease.is_active.is_(True),
            Disease.is_sensitive.is_(False),
            DiseaseCase.validation_status == "VALIDATED",
            DiseaseCase.case_date >= start,
            DiseaseCase.case_date <= end,
        )
    )

    counts = Counter(
        case_date.strftime("%Y-%m")
        for case_date in db.scalars(statement)
    )

    observations = []

    for row in weather:

        observations.append({
            **row,

            # No records is not proof of zero disease
            # occurrence or complete reporting.
            "cases": counts.get(row["month"]),
        })

    matched = [
        row for row in observations
        if row["cases"] is not None
    ]

    correlations = []

    for key, label in FACTORS.items():

        coefficient = pearson_correlation(
            [row[key] for row in matched],
            [row["cases"] for row in matched]
        )

        correlations.append({
            "factor": key,
            "label": label,
            "coefficient": coefficient,
            "sample_size": len(matched),
        })

    available = [
        row for row in correlations
        if row["coefficient"] is not None
    ]

    strongest = max(
        available,
        key=lambda row: abs(row["coefficient"]),
        default=None
    )

    peak = max(
        matched,
        key=lambda row: row["cases"],
        default=None
    )

    return {
        "data_source":
            "ERA5_WEATHER_AND_SYSTEM_CASE_RECORDS",

        "source_url":
            "https://open-meteo.com/en/docs/historical-weather-api",

        "location":
            "Krus na Ligas Reference Area, Quezon City",

        "period":
            "November 2023 - September 2026",

        "weather_model": metadata["model"],

        "requested_latitude":
            metadata["requested_latitude"],

        "requested_longitude":
            metadata["requested_longitude"],

        "grid_latitude":
            metadata["requests"][0]["grid_latitude"],

        "grid_longitude":
            metadata["requests"][0]["grid_longitude"],

        "disease_code": disease_code,
        "disease_name": TARGETS[disease_code],

        "weather_months": len(weather),

        "sample_size": len(matched),

        "missing_case_months":
            len(weather) - len(matched),

        "total_reported_cases":
            sum(counts.values()),

        "average_temperature": round(
            statistics.mean(
                row["avg_temperature"]
                for row in weather
            ),
            2
        ),

        "average_humidity": round(
            statistics.mean(
                row["avg_humidity"]
                for row in weather
            ),
            2
        ),

        "total_rainfall": round(
            sum(
                row["total_rainfall"]
                for row in weather
            ),
            2
        ),

        "monthly_observations": observations,

        "correlations": correlations,

        "strongest_correlation": strongest,

        "peak_case_month": peak,

        "record_provenance": "UNVERIFIED",

        "reporting_completeness_verified": False,

        "local_data_available": True,

        "used_in_classifier": False,

        "used_in_forecast_model": False,

        "notice": (
            "Development analysis using regional ERA5 "
            "weather estimates requested for Krus na "
            "Ligas and recorded disease cases from the "
            "system database. Disease record provenance "
            "and reporting completeness are unverified. "
            "Records may include simulated demonstration "
            "data. Missing case months are excluded from "
            "correlations rather than assumed to be zero. "
            "Results do not establish causal relationships "
            "or validated local predictive accuracy. "
            "Weather variables are not yet inputs to the "
            "deployed forecasting models."
        ),
    }


# =====================================================
# EXTENDED HISTORICAL ENVIRONMENTAL ANALYTICS
# =====================================================

from datetime import timedelta
from collections import defaultdict

EXTENDED_DAILY_FILE = (
    DATA_FOLDER / "knl_weather_daily_2021_2026.csv"
)

EXTENDED_METADATA_FILE = (
    DATA_FOLDER / "knl_weather_metadata_2021_2026.json"
)

HISTORICAL_START = date(2021, 1, 1)
HISTORICAL_END = date(2026, 11, 30)


def get_environmental_analytics(
    db: Session,
    disease_code: str = "DENGUE",
    start_date: date | None = None,
    end_date: date | None = None,
    year: int | None = None,
):

    if (
        start_date is None
        and end_date is None
        and year is None
    ):
        return _get_legacy_environmental_analytics(
            db,
            disease_code
        )

    disease_code = canonical_disease_code(
        disease_code
    )

    if disease_code not in TARGETS:
        raise ValueError("Unsupported target disease.")

    if year is not None:

        if start_date is not None or end_date is not None:
            raise ValueError(
                "Use either year or custom dates, not both."
            )

        if not 2021 <= year <= 2026:
            raise ValueError(
                "Available weather years: 2021 to 2026."
            )

        start = date(year, 1, 1)

        end = min(
            date(year, 12, 31),
            HISTORICAL_END
        )

    else:

        start = start_date or HISTORICAL_START
        end = end_date or HISTORICAL_END

    if start > end:
        raise ValueError(
            "Start date cannot be later than end date."
        )

    if start < HISTORICAL_START or end > HISTORICAL_END:
        raise ValueError(
            "Available historical weather period: "
            "2021-01-01 to 2026-11-30."
        )

    metadata = json.loads(
        EXTENDED_METADATA_FILE.read_text(
            encoding="utf-8-sig"
        )
    )

    daily = []

    with EXTENDED_DAILY_FILE.open(
        encoding="utf-8-sig",
        newline=""
    ) as file:

        for row in csv.DictReader(file):

            day = date.fromisoformat(row["date"])

            if start <= day <= end:

                temperature = float(
                    row["avg_temperature"]
                )

                humidity = float(
                    row["avg_humidity"]
                )

                rain = float(
                    row["total_rainfall"]
                )

                if not all(
                    math.isfinite(value)
                    for value in (
                        temperature,
                        humidity,
                        rain
                    )
                ):
                    raise ValueError(
                        "Invalid weather observation."
                    )

                if not 0 <= humidity <= 100 or rain < 0:
                    raise ValueError(
                        "Invalid weather measurement."
                    )

                if int(row["observed_hours"]) != 24:
                    raise ValueError(
                        "Incomplete daily weather observation."
                    )

                daily.append({
                    "date": day,
                    "avg_temperature": temperature,
                    "avg_humidity": humidity,
                    "total_rainfall": rain,
                })

    daily.sort(key=lambda row: row["date"])

    expected_days = (end - start).days + 1

    if len(daily) != expected_days:
        raise ValueError(
            "Selected weather coverage is incomplete."
        )

    for index, row in enumerate(daily):

        if row["date"] != start + timedelta(days=index):
            raise ValueError(
                "Missing or duplicate weather dates."
            )

    base_query = (
        select(DiseaseCase.case_date)
        .select_from(DiseaseCase)
        .join(
            Disease,
            Disease.id == DiseaseCase.disease_id
        )
        .where(
            Disease.code.in_(
                database_codes_for(disease_code)
            ),
            Disease.is_active.is_(True),
            Disease.is_sensitive.is_(False),
            DiseaseCase.validation_status == "VALIDATED",
        )
    )

    case_dates = list(
        db.scalars(
            base_query.where(
                DiseaseCase.case_date >= start,
                DiseaseCase.case_date <= end,
            )
        )
    )

    counts = Counter(
        item.strftime("%Y-%m")
        for item in case_dates
    )

    # Determine recorded disease boundaries.
    # These dates do not prove reporting completeness.

    from sqlalchemy import func

    coverage_query = (
        base_query.with_only_columns(
            func.min(DiseaseCase.case_date),
            func.max(DiseaseCase.case_date)
        )
    )

    first_case, last_case = db.execute(
        coverage_query
    ).one()

    grouped = defaultdict(list)

    for row in daily:

        grouped[
            row["date"].strftime("%Y-%m")
        ].append(row)

    observations = []

    for month, rows in sorted(grouped.items()):

        y, m = map(int, month.split("-"))

        calendar_days = calendar.monthrange(y, m)[1]

        month_start = date(y, m, 1)
        month_end = date(y, m, calendar_days)

        full_month = len(rows) == calendar_days

        within_case_bounds = (
            first_case is not None
            and last_case is not None
            and first_case <= month_start
            and last_case >= month_end
        )

        count = counts.get(month)

        eligible = (
            full_month
            and within_case_bounds
            and count is not None
        )

        observations.append({
            "month": month,
            "avg_temperature": round(
                statistics.mean(
                    row["avg_temperature"]
                    for row in rows
                ),
                6
            ),
            "avg_humidity": round(
                statistics.mean(
                    row["avg_humidity"]
                    for row in rows
                ),
                6
            ),
            "total_rainfall": round(
                sum(
                    row["total_rainfall"]
                    for row in rows
                ),
                6
            ),
            "observed_days": len(rows),
            "expected_days": calendar_days,
            "complete_month": full_month,
            "cases": count,
            "correlation_eligible": eligible,
        })

    matched = [
        row for row in observations
        if row["correlation_eligible"]
    ]

    correlations = []

    for factor, label in FACTORS.items():

        coefficient = pearson_correlation(
            [row[factor] for row in matched],
            [row["cases"] for row in matched]
        )

        correlations.append({
            "factor": factor,
            "label": label,
            "coefficient": coefficient,
            "sample_size": len(matched),
        })

    available = [
        row for row in correlations
        if row["coefficient"] is not None
    ]

    strongest = max(
        available,
        key=lambda row: abs(row["coefficient"]),
        default=None
    )

    peak = max(
        matched,
        key=lambda row: row["cases"],
        default=None
    )

    return {
        "data_source":
            "ERA5_WEATHER_AND_SYSTEM_CASE_RECORDS",

        "source_url": metadata["source_url"],

        "location":
            "Krus na Ligas Reference Area, Quezon City",

        "period":
            f"{start.isoformat()} to {end.isoformat()}",

        "start_date": start.isoformat(),
        "end_date": end.isoformat(),

        "available_start_date":
            HISTORICAL_START.isoformat(),

        "available_end_date":
            HISTORICAL_END.isoformat(),

        "first_case_date":
            first_case.isoformat() if first_case else None,

        "last_case_date":
            last_case.isoformat() if last_case else None,

        "weather_model": metadata["model"],

        "requested_latitude":
            metadata["requested_latitude"],

        "requested_longitude":
            metadata["requested_longitude"],

        "grid_latitude":
            metadata["requests"][0]["grid_latitude"],

        "grid_longitude":
            metadata["requests"][0]["grid_longitude"],

        "disease_code": disease_code,
        "disease_name": TARGETS[disease_code],

        "weather_days": len(daily),
        "weather_months": len(observations),

        "sample_size": len(matched),

        "missing_case_months": sum(
            row["cases"] is None
            for row in observations
        ),

        "excluded_correlation_months":
            len(observations) - len(matched),

        "total_reported_cases": sum(counts.values()),

        "matched_case_count": sum(
            row["cases"] for row in matched
        ),

        "average_temperature": round(
            statistics.mean(
                row["avg_temperature"]
                for row in daily
            ),
            2
        ),

        "average_humidity": round(
            statistics.mean(
                row["avg_humidity"]
                for row in daily
            ),
            2
        ),

        "total_rainfall": round(
            sum(
                row["total_rainfall"]
                for row in daily
            ),
            2
        ),

        "monthly_observations": observations,

        "correlations": correlations,
        "strongest_correlation": strongest,
        "peak_case_month": peak,

        "record_provenance": "UNVERIFIED",
        "reporting_completeness_verified": False,
        "local_data_available": True,

        "used_in_classifier": False,
        "used_in_forecast_model": False,

        "notice": (
            "Exploratory environmental analysis using "
            "regional ERA5 weather estimates and recorded "
            "validated disease cases. Weather summaries "
            "use the selected daily observation period. "
            "Pearson correlations exclude partial calendar "
            "months, months outside recorded disease "
            "boundaries, and months with no case records. "
            "Reporting completeness and record provenance "
            "remain unverified. Missing records are not "
            "assumed to indicate zero disease occurrence. "
            "These filtered observations do not retrain "
            "or update the existing forecasting models."
        ),
    }
