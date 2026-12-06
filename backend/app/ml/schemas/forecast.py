from pydantic import BaseModel


# =========================================================
# RUNTIME DATA SOURCE METADATA
# =========================================================

class RuntimeDataStatus(BaseModel):
    data_mode: str

    baseline_end: str

    system_coverage_start: str | None
    latest_completed_period: str
    latest_live_covered_period: str | None

    live_periods_used: int
    missing_bridge_periods: int

    freshness_status: str

    automatic_refresh: bool
    reporting_completeness_verified: bool = False
    operational_forecast_available: bool = False

    package_conversion_warning: bool = False

    forecast_generated_at: str

    message: str


# =========================================================
# DISEASE FORECASTING
# =========================================================

class DiseaseForecastSummary(BaseModel):
    disease_code: str
    disease_name: str
    model_family: str
    rmse: float
    mae: float
    mape_nonzero_pct: float | None


class HistoricalPoint(BaseModel):
    week_start: str
    case_count: float | None
    source: str


class ForecastPoint(BaseModel):
    week_start: str
    forecast_case_count: float
    lower_95: float
    upper_95: float


class DiseaseForecastDetail(BaseModel):
    disease_code: str
    disease_name: str

    model_family: str
    order: list[int]
    seasonal_order: list[int] | None

    rmse: float
    mae: float
    mape_nonzero_pct: float | None

    historical_points: list[
        HistoricalPoint
    ]

    forecast_points: list[
        ForecastPoint
    ]

    forecast_horizon_weeks: int

    runtime_data: RuntimeDataStatus

    development_status: str
    warning: str
