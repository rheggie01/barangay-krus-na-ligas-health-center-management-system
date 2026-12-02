from datetime import date
from collections import Counter

from app.services.disease_code_mapping import (
    DATABASE_TARGET_CODES,
    canonical_disease_code,
    database_codes_for,
)



from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.models.patient import Patient
from app.models.disease import Disease
from app.models.disease_case import DiseaseCase


TARGET_DISEASES = {
    "DENGUE": "Dengue",
    "ARI": "Acute Respiratory Infection",
    "ILI": "Influenza-Like Illness",
    "DIARRHEA_GASTROENTERITIS": "Diarrhea / Gastroenteritis",
}


AGE_GROUPS = [
    "0-4",
    "5-14",
    "15-24",
    "25-44",
    "45-64",
    "65+",
    "Unknown",
]


SEX_GROUPS = [
    "Male",
    "Female",
    "Unknown",
]


def age_at_date(birth_date, case_date):

    if birth_date is None or case_date is None:
        return None

    age = (
        case_date.year
        - birth_date.year
        - (
            (case_date.month, case_date.day)
            < (birth_date.month, birth_date.day)
        )
    )

    if age < 0 or age > 120:
        return None

    return age


def get_age_group(age):

    if age is None:
        return "Unknown"

    if age <= 4:
        return "0-4"

    if age <= 14:
        return "5-14"

    if age <= 24:
        return "15-24"

    if age <= 44:
        return "25-44"

    if age <= 64:
        return "45-64"

    return "65+"


def normalize_sex(value):

    normalized = str(
        value or ""
    ).strip().lower()

    if normalized in {"male", "m"}:
        return "Male"

    if normalized in {"female", "f"}:
        return "Female"

    return "Unknown"


def highest_groups(counter, allowed):

    highest = max(
        (counter[group] for group in allowed),
        default=0,
    )

    if highest == 0:
        return []

    return [
        group
        for group in allowed
        if counter[group] == highest
    ]


def get_demographic_analytics(
    db: Session,
    start_date: date | None = None,
    end_date: date | None = None,
    disease_code: str | None = None,
    street: str | None = None,
):

    if disease_code is not None:

        disease_code = canonical_disease_code(disease_code)

        if disease_code not in TARGET_DISEASES:
            raise ValueError("Invalid target disease.")

    if (
        start_date is not None
        and end_date is not None
        and start_date > end_date
    ):
        raise ValueError("Invalid date range.")

    street_expression = func.coalesce(
        func.nullif(
            func.trim(Patient.street),
            ""
        ),
        "Unknown"
    )

    statement = (
        select(
            Patient.date_of_birth,
            Patient.sex,
            DiseaseCase.case_date,
            Disease.code.label("disease_code"),
            street_expression.label("street"),
        )
        .select_from(DiseaseCase)
        .join(
            Patient,
            Patient.id == DiseaseCase.patient_id
        )
        .join(
            Disease,
            Disease.id == DiseaseCase.disease_id
        )
        .where(
            DiseaseCase.validation_status == "VALIDATED",
            Disease.is_sensitive.is_(False),
            Disease.is_active.is_(True),
            Disease.code.in_(DATABASE_TARGET_CODES),
        )
    )

    if start_date is not None:

        statement = statement.where(
            DiseaseCase.case_date >= start_date
        )

    if end_date is not None:

        statement = statement.where(
            DiseaseCase.case_date <= end_date
        )

    if disease_code:

        statement = statement.where(
            Disease.code.in_(database_codes_for(disease_code))
        )

    if street:

        street = street.strip()

        statement = statement.where(
            func.lower(street_expression)
            == street.lower()
        )

    age_counts = Counter()
    sex_counts = Counter()
    disease_counts = Counter()
    street_counts = Counter()

    age_sex_counts = Counter()
    disease_age_counts = Counter()
    disease_sex_counts = Counter()

    total = 0

    for row in db.execute(statement):

        age = age_at_date(
            row.date_of_birth,
            row.case_date
        )

        age_group = get_age_group(age)

        sex = normalize_sex(row.sex)

        code = canonical_disease_code(row.disease_code)

        street_name = row.street

        total += 1

        age_counts[age_group] += 1

        sex_counts[sex] += 1

        disease_counts[code] += 1

        street_counts[street_name] += 1

        age_sex_counts[
            (age_group, sex)
        ] += 1

        disease_age_counts[
            (code, age_group)
        ] += 1

        disease_sex_counts[
            (code, sex)
        ] += 1

    def percentage(count):

        if total == 0:
            return 0.0

        return round(
            count / total * 100,
            2
        )

    return {

        "data_source": "SYSTEM_VALIDATED_CASE_RECORDS",

        "total_cases": total,

        "filters": {

            "start_date": (
                start_date.isoformat()
                if start_date else None
            ),

            "end_date": (
                end_date.isoformat()
                if end_date else None
            ),

            "disease_code": disease_code,

            "street": street,
        },

        "age_distribution": [

            {
                "age_group": group,

                "case_count": age_counts[group],

                "percentage": percentage(
                    age_counts[group]
                ),
            }

            for group in AGE_GROUPS
        ],

        "sex_distribution": [

            {
                "sex": sex,

                "case_count": sex_counts[sex],

                "percentage": percentage(
                    sex_counts[sex]
                ),
            }

            for sex in SEX_GROUPS
        ],

        "disease_distribution": [

            {
                "disease_code": code,

                "disease_name": name,

                "case_count": disease_counts[code],

                "percentage": percentage(
                    disease_counts[code]
                ),
            }

            for code, name in TARGET_DISEASES.items()
        ],

        "age_sex_distribution": [

            {
                "age_group": group,

                "Male": age_sex_counts[
                    (group, "Male")
                ],

                "Female": age_sex_counts[
                    (group, "Female")
                ],

                "Unknown": age_sex_counts[
                    (group, "Unknown")
                ],
            }

            for group in AGE_GROUPS
        ],

        "disease_age_distribution": [

            {
                "age_group": group,

                **{
                    code: disease_age_counts[
                        (code, group)
                    ]

                    for code in TARGET_DISEASES
                }
            }

            for group in AGE_GROUPS
        ],

        "disease_sex_distribution": [

            {
                "disease_code": code,

                "disease_name": name,

                **{
                    sex: disease_sex_counts[
                        (code, sex)
                    ]

                    for sex in SEX_GROUPS
                }
            }

            for code, name in TARGET_DISEASES.items()
        ],

        "street_distribution": [

            {
                "street": name,

                "case_count": count,
            }

            for name, count in street_counts.most_common()
        ],

        "insights": {

            "highest_case_count_age_groups":
                highest_groups(
                    age_counts,
                    AGE_GROUPS[:-1]
                ),

            "highest_case_count_sex_groups":
                highest_groups(
                    sex_counts,
                    SEX_GROUPS[:-1]
                ),

            "leading_diseases":
                highest_groups(
                    disease_counts,
                    list(TARGET_DISEASES)
                ),
        },

        "notice": (
            "Counts represent validated system disease "
            "case records, not necessarily unique patients "
            "or laboratory-confirmed infections. "
            "Demographic fields reflect current stored "
            "patient information. "
            "System records may include demonstration data. "
            "Counts do not establish population risk, "
            "incidence rates or causal relationships."
        ),
    }
