from datetime import datetime, timedelta, date
from collections import Counter
from zoneinfo import ZoneInfo

import statistics
import math

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.models.disease import Disease
from app.models.disease_case import DiseaseCase

from app.services.disease_code_mapping import (
    DATABASE_TARGET_CODES,
    canonical_disease_code,
)

from app.ml.services.knl_forecast_service import (
    get_knl_forecast_report,
)


TARGETS = {
    "DENGUE": "Dengue",
    "ARI": "Acute Respiratory Infection",
    "ILI": "Influenza-like Illness",
    "DIARRHEA_GASTROENTERITIS":
        "Diarrhea / Gastroenteritis",
}

MIN_BASELINE_OBSERVATIONS = 10

THRESHOLD_MULTIPLIER = 2.0

SEASONAL_WINDOW = 2


def classify_observation(
    observed,
    baseline,
    previous_anomaly=False
):

    if (
        observed is None
        or len(baseline) < MIN_BASELINE_OBSERVATIONS
    ):

        return {
            "status": "INSUFFICIENT_DATA",
            "expected": None,
            "threshold": None,
            "is_anomaly": None,
        }

    observed = float(observed)

    baseline = [
        float(value) for value in baseline
    ]

    if (
        not math.isfinite(observed)
        or observed < 0
        or any(
            not math.isfinite(value) or value < 0
            for value in baseline
        )
    ):
        raise ValueError("Invalid case observations.")

    mean = statistics.mean(baseline)

    deviation = statistics.stdev(baseline)

    if deviation == 0:

        return {
            "status": "INSUFFICIENT_DATA",
            "expected": round(mean, 3),
            "threshold": None,
            "is_anomaly": None,
        }

    threshold = (
        mean
        + THRESHOLD_MULTIPLIER * deviation
    )

    anomaly = observed > threshold

    if anomaly and previous_anomaly:

        status = "REPEATED_ANOMALY"

    elif anomaly:

        status = "POTENTIAL_ANOMALY"

    else:

        status = "ROUTINE_MONITORING"

    return {
        "status": status,
        "expected": round(mean, 3),
        "threshold": round(threshold, 3),
        "is_anomaly": anomaly,
    }


def evaluate_historical_anomalies(points):

    points = sorted(
        points,
        key=lambda item: item["week_start"]
    )

    history = {
        date.fromisoformat(item["week_start"]):
            item["case_count"]

        for item in points
    }

    if len(history) != len(points):

        raise ValueError(
            "Duplicate historical weeks."
        )

    results = []

    previous_anomaly = False
    previous_week = None

    # Use the final 23 weeks for retrospective
    # demonstration of the anomaly method.

    for point in points[-23:]:

        week = date.fromisoformat(
            point["week_start"]
        )

        observed = point["case_count"]

        baseline = []

        # Comparable seasonal periods from the
        # preceding two years.
        # Only historical observations before
        # the evaluated week are used.

        for annual_lag in [52, 104]:

            for offset in range(
                -SEASONAL_WINDOW,
                SEASONAL_WINDOW + 1
            ):

                reference = (
                    week
                    - timedelta(
                        weeks=annual_lag + offset
                    )
                )

                value = history.get(reference)

                if (
                    reference < week
                    and value is not None
                    and math.isfinite(float(value))
                ):

                    baseline.append(float(value))

        consecutive = (
            previous_week is not None
            and week - previous_week
            == timedelta(days=7)
            and previous_anomaly
        )

        result = classify_observation(
            observed,
            baseline,
            previous_anomaly=consecutive
        )

        results.append({

            "week_start": week.isoformat(),

            "observed": observed,

            "baseline_observations": len(baseline),

            **result

        })

        previous_anomaly = (
            result["is_anomaly"] is True
        )

        previous_week = week

    return results


def get_latest_completed_week():

    today = datetime.now(
        ZoneInfo("Asia/Manila")
    ).date()

    current_monday = (
        today - timedelta(days=today.weekday())
    )

    return current_monday - timedelta(days=7)


def get_outbreak_monitoring(db: Session):

    report = get_knl_forecast_report()

    latest_week = get_latest_completed_week()

    end_exclusive = (
        latest_week + timedelta(days=7)
    )

    statement = (
        select(
            Disease.code,
            func.count(DiseaseCase.id)
        )
        .select_from(DiseaseCase)
        .join(
            Disease,
            Disease.id == DiseaseCase.disease_id
        )
        .where(
            Disease.code.in_(DATABASE_TARGET_CODES),
            Disease.is_active.is_(True),
            Disease.is_sensitive.is_(False),
            DiseaseCase.validation_status
                == "VALIDATED",
            DiseaseCase.case_date >= latest_week,
            DiseaseCase.case_date < end_exclusive,
        )
        .group_by(Disease.code)
    )

    counts = Counter()

    for code, count in db.execute(statement):

        canonical = canonical_disease_code(code)

        counts[canonical] += int(count)

    diseases = {}

    for code, name in TARGETS.items():

        source = report["diseases"][code]

        results = evaluate_historical_anomalies(
            source["historical_points"]
        )

        signals = [
            row for row in results
            if row["is_anomaly"] is True
        ]

        current_count = counts.get(code)

        # Unverified reporting coverage prevents
        # current operational alert classification.

        if current_count is None:

            current_status = "INSUFFICIENT_DATA"

        else:

            current_status = "UNVERIFIED_COVERAGE"

        # Do not disclose very small current
        # disease counts in this summary.

        display_count = (
            current_count
            if current_count is not None
            and current_count >= 5
            else None
        )

        diseases[code] = {

            "disease_code": code,

            "disease_name": name,

            "historical_results": results,

            "historical_anomaly_weeks": len(signals),

            "repeated_anomaly_weeks": sum(
                row["status"] == "REPEATED_ANOMALY"
                for row in results
            ),

            "evaluated_weeks": sum(
                row["is_anomaly"] is not None
                for row in results
            ),

            "latest_historical_result":
                results[-1] if results else None,

            "current_observed_cases": display_count,

            "current_status": current_status,

            "operational_alert_available": False,

        }

    return {

        "method": "SEASONAL_HISTORICAL_THRESHOLD",

        "threshold_multiplier":
            THRESHOLD_MULTIPLIER,

        "minimum_baseline_observations":
            MIN_BASELINE_OBSERVATIONS,

        "historical_start":
            report["history_start"],

        "historical_end":
            report["history_end"],

        "historical_evaluation_weeks": 23,

        "latest_completed_week":
            latest_week.isoformat(),

        "latest_completed_week_end":
            (
                end_exclusive - timedelta(days=1)
            ).isoformat(),

        "monitored_diseases": len(diseases),

        "total_historical_anomaly_signals": sum(
            item["historical_anomaly_weeks"]
            for item in diseases.values()
        ),

        "reporting_completeness_verified": False,

        "record_provenance": "UNVERIFIED",

        "operational_alert_available": False,

        "diseases": diseases,

        "notice": (
            "Retrospective development anomaly analysis "
            "using recorded historical cases. Thresholds "
            "are based on comparable weeks from the "
            "preceding two years. Signals are not confirmed "
            "outbreaks. Current operational alerts are "
            "withheld because reporting completeness and "
            "record provenance are unverified. This method "
            "has not been validated against confirmed "
            "outbreak events."
        ),
    }
