"""Geographic service regression tests. All data is fictional and in-memory.

Includes regression coverage for normalization before SQL suppression\nand masking of unrecognized street labels.
"""
from datetime import date

import pytest
from sqlalchemy import (
    Boolean, Column, Date, Integer, MetaData, String, Table,
    create_engine, insert, update,
)
from sqlalchemy.orm import Session

from app.models.disease import Disease
from app.models.disease_case import DiseaseCase
from app.models.patient import Patient
from app.schemas.surveillance import DiseaseStreetCountResponse
from app.services.surveillance_service import get_disease_cases_by_street

DAY = date(2026, 12, 3)


@pytest.fixture
def geography():
    # Minimal tables with the actual ORM table names and queried columns.
    # This exercises real service SQL without connecting to configured MySQL.
    engine = create_engine("sqlite+pysqlite:///:memory:")
    metadata = MetaData()
    diseases = Table(
        Disease.__table__.name, metadata,
        Column("id", Integer, primary_key=True),
        Column("code", String), Column("name", String),
        Column("is_active", Boolean), Column("is_sensitive", Boolean),
    )
    patients = Table(
        Patient.__table__.name, metadata,
        Column("id", Integer, primary_key=True),
        Column("street", String),
    )
    cases = Table(
        DiseaseCase.__table__.name, metadata,
        Column("id", Integer, primary_key=True),
        Column("patient_id", Integer), Column("disease_id", Integer),
        Column("case_date", Date), Column("validation_status", String),
    )
    metadata.create_all(engine)
    with Session(engine) as db:
        db.execute(insert(diseases), [
            dict(id=i, code=code, name=code, is_active=active, is_sensitive=sensitive)
            for i, code, active, sensitive in [
                (1, "ARI", True, False), (2, "DENGUE", True, False),
                (3, "ILI", True, True), (4, "GE", True, False),
                (5, "HYPERTENSION", True, False), (6, "DENG", False, False),
            ]
        ])
        serial = 0

        def add(street, n, disease=1, status="VALIDATED", day=DAY):
            nonlocal serial
            ids = list(range(serial + 1, serial + n + 1))
            serial += n
            db.execute(insert(patients), [dict(id=i, street=street) for i in ids])
            db.execute(insert(cases), [
                dict(id=i, patient_id=i, disease_id=disease,
                     case_date=day, validation_status=status) for i in ids
            ])
            return ids

        def fetch(**kwargs):
            return get_disease_cases_by_street(db, **kwargs)

        yield add, fetch, db, cases
    engine.dispose()


@pytest.mark.parametrize("count,visible", [(0, False), (1, False), (4, False), (5, True), (6, True)])
def test_geographic_threshold(geography, count, visible):
    add, fetch, *_ = geography
    if count:
        add("Angeles St.", count)
    rows = fetch()
    assert bool(rows) is visible
    if visible:
        assert rows[0]["case_count"] == count


def test_pending_and_rejected_do_not_make_small_group_visible(geography):
    add, fetch, *_ = geography
    add("Angeles St.", 4)
    add("Angeles St.", 3, status="PENDING")
    add("Angeles St.", 2, status="REJECTED")
    assert fetch() == []


def test_newly_validated_case_refreshes_query(geography):
    add, fetch, db, cases = geography
    add("Angeles St.", 4)
    [case_id] = add("Angeles St.", 1, status="PENDING")
    assert fetch() == []
    db.execute(update(cases).where(cases.c.id == case_id).values(validation_status="VALIDATED"))
    assert fetch()[0]["case_count"] == 5


@pytest.mark.parametrize("flags", [{}, {"include_sensitive": True}, {"sensitive_only": True}])
def test_sensitive_target_never_geographically_disclosed(geography, flags):
    add, fetch, *_ = geography
    add("Angeles St.", 6, disease=3)
    assert fetch(**flags) == []


def test_inactive_and_non_target_excluded(geography):
    add, fetch, *_ = geography
    add("Angeles St.", 6, disease=5)
    add("Angeles St.", 6, disease=6)
    assert fetch() == []


def test_groups_are_independent_by_street_and_disease(geography):
    add, fetch, *_ = geography
    add("Angeles St.", 3)
    add("Baluyot St.", 3)
    add("Angeles St.", 3, disease=2)
    assert fetch() == []
    add("Angeles St.", 2)
    assert [(r["street"], r["code"], r["case_count"]) for r in fetch()] == [
        ("Angeles St.", "ARI", 5)
    ]


def test_date_filter_inclusive_and_before_suppression(geography):
    add, fetch, *_ = geography
    add("Angeles St.", 2, day=date(2026, 12, 1))
    add("Angeles St.", 3, day=date(2026, 12, 5))
    add("Angeles St.", 6, day=date(2026, 11, 30))
    add("Angeles St.", 6, day=date(2026, 12, 6))
    assert fetch(start_date=date(2026, 12, 1), end_date=date(2026, 12, 5))[0]["case_count"] == 5
    assert fetch(start_date=date(2026, 12, 2), end_date=date(2026, 12, 5)) == []


def test_disease_filter_and_canonical_code(geography):
    add, fetch, *_ = geography
    add("Angeles St.", 6, disease=1)
    add("Angeles St.", 5, disease=4)
    rows = fetch(disease_id=4)
    assert len(rows) == 1
    assert rows[0]["code"] == "DIARRHEA_GASTROENTERITIS"
    assert rows[0]["case_count"] == 5
    assert fetch(disease_id=999) == []


def test_backend_group_sort_and_tie_break(geography):
    add, fetch, *_ = geography
    add("Baluyot St.", 5)
    add("Angeles St.", 5)
    add("Flores St.", 9)
    assert [(r["street"], r["case_count"]) for r in fetch()] == [
        ("Flores St.", 9), ("Angeles St.", 5), ("Baluyot St.", 5)
    ]


def test_response_fields_are_aggregate_only(geography):
    add, fetch, *_ = geography
    add("Angeles St.", 5)
    [row] = fetch()
    assert set(row) == {"street", "disease_id", "code", "name", "case_count"}
    assert DiseaseStreetCountResponse(**row).model_dump() == row


def test_aliases_should_merge_before_suppression(geography):
    add, fetch, *_ = geography
    add("Angeles", 3)
    add("Angeles St.", 2)
    rows = fetch()
    assert len(rows) == 1
    assert rows[0]["street"] == "Angeles St."
    assert rows[0]["case_count"] == 5


def test_unrecognized_address_text_should_not_leave_service(geography):
    add, fetch, *_ = geography
    raw = "UNIT 999 FICTIONAL PRIVATE ADDRESS"
    add(raw, 5)
    rows = fetch()
    assert [(r["street"], r["case_count"]) for r in rows] == [("Unmapped street", 5)]


def test_geographic_alias_whitespace_normalization(geography):
    add, fetch, *_ = geography
    add("  ANGELES   ST  ", 2)
    add("angeles\tst.", 1)
    add("Angeles", 2)
    assert [(r["street"], r["case_count"]) for r in fetch()] == [
        ("Angeles St.", 5)
    ]


def test_geographic_unmapped_small_groups_do_not_pool(geography):
    add, fetch, *_ = geography
    add("FICTIONAL ADDRESS ALPHA", 3)
    add("FICTIONAL ADDRESS BETA", 3)
    assert fetch() == []


def test_geographic_unmapped_eligible_groups_are_masked(geography):
    add, fetch, *_ = geography
    add("FICTIONAL ADDRESS ALPHA", 5)
    add("FICTIONAL ADDRESS BETA", 6)
    add("FICTIONAL ADDRESS GAMMA", 4)
    assert [(r["street"], r["case_count"]) for r in fetch()] == [
        ("Unmapped street", 11)
    ]


def test_geographic_unknown_never_uses_raw_address(geography):
    add, fetch, *_ = geography
    add("", 3)
    add(" Unknown ", 2)
    assert [(r["street"], r["case_count"]) for r in fetch()] == [
        ("Unknown", 5)
    ]


def test_geographic_aliases_do_not_bypass_status_or_disease_filters(geography):
    add, fetch, *_ = geography
    add("Angeles", 3)
    add("Angeles St.", 2, status="REJECTED")
    add("Angeles St.", 2, disease=2)
    add("Angeles St.", 6, disease=3)
    assert fetch() == []


def test_geographic_unmapped_small_group_not_added_to_eligible_street(geography):
    add, fetch, *_ = geography
    add("Angeles St.", 5)
    add("999 Angeles St. UNIT FICTIONAL", 4)
    assert [(r["street"], r["case_count"]) for r in fetch()] == [
        ("Angeles St.", 5)
    ]
