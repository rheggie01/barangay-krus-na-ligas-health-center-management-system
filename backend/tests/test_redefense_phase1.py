"""Synthetic fixtures only; no production database or credentials required."""
import importlib.util
from pathlib import Path
from datetime import date

import pytest
import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy.orm import Session

from app.models.patient import Patient
from app.schemas.patient import PatientCreate
from app.services.patient_service import create_patient, DuplicatePatientError


@pytest.fixture
def db():
    engine = sa.create_engine('sqlite://')
    Patient.__table__.create(engine)
    with Session(engine) as session:
        yield session
    engine.dispose()


def payload(**changes):
    return PatientCreate(**dict(dict(first_name='Demo Sample', last_name='Person',
        date_of_birth=date(2000, 1, 1), sex='Male', address='Synthetic address 1',
        contact_number='09123456789'), **changes))


def test_exact_duplicate_rejected_even_after_review(db):
    create_patient(db, payload())
    with pytest.raises(DuplicatePatientError) as e:
        create_patient(db, payload(first_name='DEMO   sample'), reviewed_distinct_patient=True)
    assert not e.value.review_allowed
    assert db.scalar(sa.select(sa.func.count()).select_from(Patient)) == 1


def test_likely_match_requires_review_and_allows_distinct_patient(db):
    create_patient(db, payload())
    new = payload(middle_name='Different', address='Synthetic address 2')
    with pytest.raises(DuplicatePatientError) as e:
        create_patient(db, new)
    assert e.value.review_allowed
    create_patient(db, new, reviewed_distinct_patient=True)
    assert db.scalar(sa.select(sa.func.count()).select_from(Patient)) == 2
    with pytest.raises(DuplicatePatientError) as e:
        create_patient(db, new, reviewed_distinct_patient=True)
    assert not e.value.review_allowed


def test_different_birth_date_allowed(db):
    create_patient(db, payload())
    create_patient(db, payload(date_of_birth=date(2001, 1, 1)))
    assert db.scalar(sa.select(sa.func.count()).select_from(Patient)) == 2


def test_inactive_record_still_checked(db):
    original = create_patient(db, payload())
    original.record_status = 'INACTIVE'
    db.commit()
    with pytest.raises(DuplicatePatientError):
        create_patient(db, payload())


def migration():
    path = Path(__file__).resolve().parents[1] / 'alembic/versions/f6a21d09c483_active_surveillance_schema.py'
    spec = importlib.util.spec_from_file_location('redefense_migration', path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_migration_adds_columns_and_protects_unknown_codes():
    engine = sa.create_engine('sqlite://')
    with engine.begin() as conn:
        conn.execute(sa.text('CREATE TABLE patients (id INTEGER PRIMARY KEY, first_name TEXT)'))
        conn.execute(sa.text("INSERT INTO patients VALUES (1, 'Synthetic')"))
        conn.execute(sa.text('CREATE TABLE diseases (id INTEGER PRIMARY KEY, code TEXT)'))
        conn.execute(sa.text("INSERT INTO diseases VALUES (1, 'ARI'), (2, 'HIV'), (3, 'OTHER')"))
        mod = migration()
        with Operations.context(MigrationContext.configure(conn)):
            mod.upgrade()
            mod.upgrade()
        assert {'suffix','barangay','city'} <= {c['name'] for c in sa.inspect(conn).get_columns('patients')}
        assert {'transmission_type','is_communicable','is_reportable','is_sensitive','privacy_category'} <= {c['name'] for c in sa.inspect(conn).get_columns('diseases')}
        assert conn.execute(sa.text('SELECT first_name FROM patients')).scalar_one() == 'Synthetic'
        assert conn.execute(sa.text('SELECT is_sensitive FROM diseases ORDER BY id')).scalars().all() == [0,1,1]
    engine.dispose()


def test_migration_preserves_existing_columns_and_sensitive_flags():
    engine = sa.create_engine('sqlite://')
    with engine.begin() as conn:
        conn.execute(sa.text('CREATE TABLE patients (id INTEGER PRIMARY KEY, suffix TEXT)'))
        conn.execute(sa.text("INSERT INTO patients VALUES (1, 'Jr.')"))
        conn.execute(sa.text('CREATE TABLE diseases (id INTEGER PRIMARY KEY, code TEXT, is_sensitive BOOLEAN, privacy_category TEXT)'))
        conn.execute(sa.text("INSERT INTO diseases VALUES (1, 'ARI', 1, 'CUSTOM'), (2, 'OTHER', 0, 'STANDARD')"))
        with Operations.context(MigrationContext.configure(conn)):
            migration().upgrade()
        assert conn.execute(sa.text('SELECT suffix FROM patients')).scalar_one() == 'Jr.'
        assert conn.execute(sa.text('SELECT is_sensitive, privacy_category FROM diseases ORDER BY id')).all() == [(1,'CUSTOM'),(0,'STANDARD')]
    engine.dispose()


@pytest.mark.parametrize('role', ['SYSTEM_ADMIN','HEALTH_CENTER_ADMIN','DOCTOR','NURSE','MIDWIFE','BHW'])
def test_doctor_validation_policy_even_if_permission_granted(role):
    from types import SimpleNamespace as Obj
    from fastapi import HTTPException
    from app.services.clinical_authorization import require_doctor_validation
    user = Obj(roles=[Obj(name=role, permissions=[Obj(code='DISEASE_CASE_VALIDATE')])])
    if role == 'DOCTOR':
        assert require_doctor_validation(user) is user
    else:
        with pytest.raises(HTTPException) as e:
            require_doctor_validation(user)
        assert e.value.status_code == 403


def test_doctor_without_permission_denied():
    from types import SimpleNamespace as Obj
    from fastapi import HTTPException
    from app.services.clinical_authorization import require_doctor_validation
    with pytest.raises(HTTPException) as e:
        require_doctor_validation(Obj(roles=[Obj(name='DOCTOR', permissions=[])]))
    assert e.value.status_code == 403
