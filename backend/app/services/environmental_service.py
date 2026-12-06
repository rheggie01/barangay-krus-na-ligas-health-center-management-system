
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


def get_environmental_analytics(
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
