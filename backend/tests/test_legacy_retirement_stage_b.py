
import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.services.user_service import (
    _legacy_user_reference_counts,
)


def test_absent_legacy_tables():
    engine = create_engine("sqlite://")

    with Session(engine) as db:
        assert _legacy_user_reference_counts(db, 99) == {}

    engine.dispose()


@pytest.mark.parametrize(
    "table,column",
    [
        ("consultation_medicines", "dispensed_by"),
        ("inventory_transactions", "recorded_by"),
        ("medicine_dispensings", "dispensed_by"),
    ],
)
def test_existing_historical_references(table, column):
    engine = create_engine("sqlite://")

    with Session(engine) as db:
        db.execute(text(
            f"CREATE TABLE {table} ({column} INTEGER)"
        ))

        db.execute(text(
            f"INSERT INTO {table} VALUES (99), (99), (12)"
        ))

        assert _legacy_user_reference_counts(db, 99) == {
            table: 2
        }

        assert _legacy_user_reference_counts(db, 12) == {
            table: 1
        }

        assert _legacy_user_reference_counts(db, 88) == {
            table: 0
        }

    engine.dispose()


def test_unknown_historical_schema_fails_closed():
    engine = create_engine("sqlite://")

    with Session(engine) as db:
        db.execute(text(
            "CREATE TABLE inventory_transactions (id INTEGER)"
        ))

        with pytest.raises(
            ValueError,
            match="Historical reference verification failed"
        ):
            _legacy_user_reference_counts(db, 99)

    engine.dispose()
