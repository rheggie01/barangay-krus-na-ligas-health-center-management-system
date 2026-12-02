from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.consultation import Consultation
from app.models.disease import Disease

from app.services.disease_code_mapping import (
    database_codes_for,
)
from app.models.disease_case import DiseaseCase


LOCAL_TIMEZONE = ZoneInfo(
    "Asia/Manila"
)


# =========================================================
# CURRENT PERIOD HELPERS
# =========================================================

def local_today() -> date:
    return datetime.now(
        LOCAL_TIMEZONE
    ).date()


def monday_of_week(
    value: date,
) -> date:
    return (
        value
        - timedelta(
            days=value.weekday()
        )
    )


def latest_completed_week_start() -> date:
    """
    Disease forecasting uses Monday-Sunday weeks.

    The currently open week is not treated as complete.
    """
    current_week_start = monday_of_week(
        local_today()
    )

    return (
        current_week_start
        - timedelta(
            days=7
        )
    )


def current_week_start() -> date:
    return monday_of_week(
        local_today()
    )








# =========================================================
# DATABASE COVERAGE
# =========================================================

def get_consultation_coverage_start(
    db: Session,
) -> date | None:
    value = db.scalar(
        select(
            func.min(
                Consultation.consultation_date
            )
        )
    )

    if value is None:
        return None

    if isinstance(
        value,
        datetime,
    ):
        return value.date()

    return pd.Timestamp(
        value
    ).date()




# =========================================================
# DISEASE LIVE SERIES
# =========================================================

def get_validated_disease_week_counts(
    db: Session,
    *,
    disease_code: str,
    start_week: date,
    end_week: date,
) -> dict[date, int]:
    """
    Aggregate only doctor/authorized validated disease cases.

    Weeks are Monday-Sunday.
    """
    end_date = (
        end_week
        + timedelta(
            days=6
        )
    )

    statement = (
        select(
            DiseaseCase.case_date
        )
        .join(
            Disease,
            Disease.id
            == DiseaseCase.disease_id,
        )
        .where(
            Disease.code.in_(
                database_codes_for(disease_code)
            ),
            Disease.is_active.is_(True),
            Disease.is_sensitive.is_(False),
            DiseaseCase.validation_status
            == "VALIDATED",
            DiseaseCase.case_date
            >= start_week,
            DiseaseCase.case_date
            <= end_date,
        )
    )

    rows = db.scalars(
        statement
    ).all()

    counts: dict[date, int] = {}

    for case_date in rows:
        week = monday_of_week(
            case_date
        )

        counts[week] = (
            counts.get(
                week,
                0,
            )
            + 1
        )

    return counts


def build_dynamic_disease_series(
    db: Session,
    *,
    baseline_frame: pd.DataFrame,
    disease_code: str,
) -> tuple[pd.Series, dict[str, Any]]:
    disease_baseline = (
        baseline_frame[
            baseline_frame[
                "disease_label"
            ]
            == disease_code
        ]
        .sort_values(
            "week_start"
        )
        .copy()
    )

    if disease_baseline.empty:
        raise ValueError(
            "No baseline disease history "
            f"for {disease_code}."
        )

    disease_baseline[
        "week_start"
    ] = pd.to_datetime(
        disease_baseline[
            "week_start"
        ]
    )

    baseline_series = pd.Series(
        data=(
            disease_baseline[
                "validated_case_count"
            ]
            .astype(float)
            .to_numpy()
        ),
        index=(
            disease_baseline[
                "week_start"
            ]
        ),
        dtype=float,
    )

    baseline_series.index = pd.DatetimeIndex(
        baseline_series.index
    )

    baseline_end = (
        baseline_series.index[-1]
        .date()
    )

    completed_week = (
        latest_completed_week_start()
    )

    next_baseline_week = (
        baseline_end
        + timedelta(
            days=7
        )
    )

    coverage_date = (
        get_consultation_coverage_start(
            db
        )
    )

    if completed_week < next_baseline_week:
        metadata = {
            "data_mode":
                "BASELINE_ONLY",

            "baseline_end":
                baseline_end.isoformat(),

            "system_coverage_start":
                (
                    coverage_date.isoformat()
                    if coverage_date
                    else None
                ),

            "latest_completed_period":
                completed_week.isoformat(),

            "latest_live_covered_period":
                None,

            "live_periods_used":
                0,

            "missing_bridge_periods":
                0,

            "freshness_status":
                "BASELINE_CURRENT",

            "automatic_refresh":
                True,
        }

        return (
            baseline_series.asfreq(
                "W-MON"
            ),
            metadata,
        )

    extension_index = pd.date_range(
        start=next_baseline_week,
        end=completed_week,
        freq="W-MON",
    )

    extension = pd.Series(
        np.nan,
        index=extension_index,
        dtype=float,
    )

    live_periods_used = 0
    missing_bridge_periods = len(
        extension
    )
    latest_live_covered = None

    if coverage_date is not None:
        coverage_week = max(
            monday_of_week(
                coverage_date
            ),
            next_baseline_week,
        )

        if coverage_week <= completed_week:
            covered_index = pd.date_range(
                start=coverage_week,
                end=completed_week,
                freq="W-MON",
            )

            # Once the consultation module is operating,
            # no validated case for a disease in a completed
            # week means an observed zero for that disease.
            extension.loc[
                covered_index
            ] = 0.0

            live_counts = (
                get_validated_disease_week_counts(
                    db,
                    disease_code=disease_code,
                    start_week=coverage_week,
                    end_week=completed_week,
                )
            )

            for (
                week,
                count,
            ) in live_counts.items():
                timestamp = pd.Timestamp(
                    week
                )

                if timestamp in extension.index:
                    extension.loc[
                        timestamp
                    ] = float(
                        count
                    )

            live_periods_used = len(
                covered_index
            )

            missing_bridge_periods = int(
                extension.isna().sum()
            )

            latest_live_covered = (
                completed_week
            )

    combined = pd.concat(
        [
            baseline_series,
            extension,
        ]
    ).asfreq(
        "W-MON"
    )

    if live_periods_used > 0:
        data_mode = (
            "BASELINE_PLUS_LIVE_DATABASE"
        )

        freshness_status = (
            "LIVE_CURRENT"
        )

    elif coverage_date is None:
        data_mode = (
            "BASELINE_ONLY"
        )

        freshness_status = (
            "NO_SYSTEM_ACTIVITY"
        )

    else:
        data_mode = (
            "BASELINE_WITH_MISSING_BRIDGE"
        )

        freshness_status = (
            "NO_COMPLETED_LIVE_DATA"
        )

    metadata = {
        "data_mode":
            data_mode,

        "baseline_end":
            baseline_end.isoformat(),

        "system_coverage_start":
            (
                coverage_date.isoformat()
                if coverage_date
                else None
            ),

        "latest_completed_period":
            completed_week.isoformat(),

        "latest_live_covered_period":
            (
                latest_live_covered.isoformat()
                if latest_live_covered
                else None
            ),

        "live_periods_used":
            live_periods_used,

        "missing_bridge_periods":
            missing_bridge_periods,

        "freshness_status":
            freshness_status,

        "automatic_refresh":
            True,
    }

    return (
        combined,
        metadata,
    )


# =========================================================
# MEDICINE INVENTORY MATCHING
# =========================================================









# =========================================================
# MEDICINE LIVE SERIES
# =========================================================
