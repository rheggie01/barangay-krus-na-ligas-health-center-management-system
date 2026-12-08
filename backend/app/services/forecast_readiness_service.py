from datetime import date, datetime, timedelta
from collections import Counter
from zoneinfo import ZoneInfo

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.models.disease import Disease
from app.models.disease_case import DiseaseCase

from app.services.disease_code_mapping import (
    DATABASE_TARGET_CODES,
    canonical_disease_code,
)

TARGETS = {
    "DENGUE": "Dengue",
    "ARI": "Acute Respiratory Infection",
    "ILI": "Influenza-like Illness",
    "DIARRHEA_GASTROENTERITIS":
        "Diarrhea / Gastroenteritis",
}


def as_date(value):

    if isinstance(value, datetime):
        return value.date()

    return value


def monday_of_week(value):

    value = as_date(value)

    return value - timedelta(
        days=value.weekday()
    )


def get_forecast_readiness(
    db: Session,
    forecast_report: dict,
    today: date | None = None,
):

    today = today or datetime.now(
        ZoneInfo("Asia/Manila")
    ).date()

    current_week = monday_of_week(today)

    last_completed_week = (
        current_week - timedelta(days=7)
    )

    history_end = date.fromisoformat(
        forecast_report["history_end"]
    )

    saved_forecast_week = date.fromisoformat(
        forecast_report["forecast_week"]
    )

    next_history_week = (
        history_end + timedelta(days=7)
    )

    filters = (
        Disease.code.in_(DATABASE_TARGET_CODES),
        Disease.is_active.is_(True),
        Disease.is_sensitive.is_(False),
        DiseaseCase.validation_status == "VALIDATED",
    )

    # Latest eligible validated case per disease.

    latest_statement = (
        select(
            Disease.code,
            func.max(DiseaseCase.case_date),
            func.count(DiseaseCase.id),
        )
        .select_from(DiseaseCase)
        .join(
            Disease,
            Disease.id == DiseaseCase.disease_id
        )
        .where(
            *filters,
            DiseaseCase.case_date <= today,
        )
        .group_by(Disease.code)
    )

    latest_dates = {}
    total_counts = Counter()

    for code, last, count in db.execute(
        latest_statement
    ):

        canonical = canonical_disease_code(code)

        last = as_date(last)

        if last is not None:

            previous = latest_dates.get(canonical)

            if previous is None or last > previous:
                latest_dates[canonical] = last

        total_counts[canonical] += int(count)

    # Query additional weeks after the fixed
    # historical forecasting dataset.

    weekly_statement = (
        select(
            DiseaseCase.case_date,
            Disease.code,
            func.count(DiseaseCase.id)
        )
        .select_from(DiseaseCase)
        .join(
            Disease,
            Disease.id == DiseaseCase.disease_id
        )
        .where(
            *filters,
            DiseaseCase.case_date >= next_history_week,
            DiseaseCase.case_date < current_week,
        )
        .group_by(
            DiseaseCase.case_date,
            Disease.code
        )
    )

    counts = Counter()

    observed_days = {}

    for case_date, code, count in db.execute(
        weekly_statement
    ):

        case_date = as_date(case_date)

        week = monday_of_week(case_date)

        canonical = canonical_disease_code(code)

        counts[(week, canonical)] += int(count)

        observed_days.setdefault(
            (week, canonical),
            set()
        ).add(case_date)

    weeks = []

    week = next_history_week

    while week <= last_completed_week:

        weeks.append(week)

        week += timedelta(days=7)

    diseases = {}

    for code, name in TARGETS.items():

        latest = latest_dates.get(code)

        missing_weeks = []

        recorded_weeks = []

        for week in weeks:

            count = counts.get((week, code))

            if count is None:

                missing_weeks.append(
                    week.isoformat()
                )

            else:

                recorded_weeks.append({

                    "week_start":
                        week.isoformat(),

                    "recorded_cases":
                        count if count >= 5 else None,

                    "days_with_case_records":
                        len(
                            observed_days[
                                (week, code)
                            ]
                        ),

                    "coverage_verified": False,

                })

        if latest is None:

            status = "NO_VALIDATED_RECORDS"

        elif latest < last_completed_week:

            status = "OUTDATED"

        else:

            status = "COVERAGE_UNVERIFIED"

        diseases[code] = {

            "disease_code": code,

            "disease_name": name,

            "latest_record_date":
                latest.isoformat()
                if latest else None,

            "total_validated_cases":
                total_counts[code],

            "missing_weeks":
                missing_weeks,

            "missing_week_count":
                len(missing_weeks),

            "weeks_with_records":
                recorded_weeks,

            "status": status,

            "reporting_completeness_verified":
                False,

            "operational_forecast_available":
                False,

        }

    missing_all = [

        week.isoformat()

        for week in weeks

        if all(
            (week, code) not in counts
            for code in TARGETS
        )

    ]

    latest_overall = max(
        latest_dates.values(),
        default=None
    )

    return {

        "checked_at":
            datetime.now(
                ZoneInfo("Asia/Manila")
            ).isoformat(),

        "current_date":
            today.isoformat(),

        "current_week":
            current_week.isoformat(),

        "last_completed_week":
            last_completed_week.isoformat(),

        "last_completed_week_end":
            (
                last_completed_week
                + timedelta(days=6)
            ).isoformat(),

        "latest_validated_record":
            latest_overall.isoformat()
            if latest_overall else None,

        "historical_dataset_end":
            history_end.isoformat(),

        "saved_forecast_week":
            saved_forecast_week.isoformat(),

        "forecast_is_outdated":
            saved_forecast_week < current_week,

        "weeks_without_target_records":
            missing_all,

        "missing_week_count":
            len(missing_all),

        "total_validated_target_cases":
            sum(total_counts.values()),

        "reporting_completeness_verified":
            False,

        "record_provenance":
            "UNVERIFIED",

        "automatic_data_check":
            True,

        "automatic_model_refitting":
            False,

        "operational_forecast_available":
            False,

        "diseases": diseases,

        "notice": (
            "Data readiness is checked against the "
            "current database whenever the report "
            "is requested. Missing reporting weeks "
            "are not treated as zero disease occurrence. "
            "The presence of case records does not "
            "establish complete reporting. Current "
            "operational forecasts remain unavailable "
            "until reporting coverage and record "
            "provenance are verified."
        ),

    }
