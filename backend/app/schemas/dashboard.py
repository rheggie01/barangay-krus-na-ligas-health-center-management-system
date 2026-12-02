from pydantic import BaseModel


class DashboardDiseaseCase(BaseModel):
    disease_id: int
    code: str
    name: str
    case_count: int


class DashboardRecentConsultation(BaseModel):
    consultation_id: int
    patient_id: int
    patient_name: str
    diagnosis: str | None
    consultation_date: str


class DashboardSummaryResponse(BaseModel):
    total_patients: int

    consultations_today: int
    consultations_this_week: int

    disease_cases_this_week: list[
        DashboardDiseaseCase
    ]

    recent_consultations: list[
        DashboardRecentConsultation
    ]