"""Initialize target disease master entries for development testing."""

from sqlalchemy import func, select, text

from app.db.session import SessionLocal
from app.models.disease import Disease
from app.services.disease_code_mapping import database_codes_for


TARGET_DISEASES = (
    ("ARI", "Acute Respiratory Infection"),
    ("ILI", "Influenza-like Illness"),
    ("DENGUE", "Dengue"),
    ("DIARRHEA_GASTROENTERITIS", "Diarrhea / Gastroenteritis"),
)


def seed_target_diseases(db):
    created = 0
    reused = 0

    try:
        for code, name in TARGET_DISEASES:
            aliases = database_codes_for(code)

            matches = db.scalars(
                select(Disease).where(
                    func.upper(
                        func.trim(Disease.code)
                    ).in_(aliases)
                )
            ).all()

            name_matches = db.scalars(
                select(Disease).where(
                    func.lower(
                        func.trim(Disease.name)
                    ) == name.lower()
                )
            ).all()

            if len(matches) > 1 or len(name_matches) > 1:
                raise RuntimeError(
                    f"Ambiguous disease mapping: {code}"
                )

            if name_matches and (
                not matches
                or name_matches[0].id != matches[0].id
            ):
                raise RuntimeError(
                    f"Disease name conflict: {code}"
                )

            if matches:
                existing = matches[0]

                if not existing.is_active:
                    raise RuntimeError(
                        f"Inactive target requires review: {code}"
                    )

                reused += 1
                print(f"[REUSED] {code} -> {existing.code}")
                continue

            db.add(
                Disease(
                    code=code,
                    name=name,
                    description=(
                        "Development target disease master. "
                        "Surveillance metadata requires authorized review."
                    ),
                    is_communicable=False,
                    is_reportable=False,
                    is_sensitive=False,
                    privacy_category="STANDARD",
                    is_active=True,
                )
            )

            db.flush()
            created += 1
            print(f"[CREATED] {code}")

        db.commit()

        return created, reused

    except Exception:
        db.rollback()
        raise


def main():
    with SessionLocal() as db:

        active = db.execute(
            text("SELECT DATABASE()")
        ).scalar_one()

        if active != "healthpredict_fresh_install_20261206":
            raise RuntimeError(
                "Only the fresh installation test database is authorized."
            )

        created, reused = seed_target_diseases(db)

        print()
        print("TARGET DISEASE INITIALIZATION COMPLETE")
        print("Created:", created)
        print("Reused:", reused)
        print("Development configuration only.")


if __name__ == "__main__":
    main()
