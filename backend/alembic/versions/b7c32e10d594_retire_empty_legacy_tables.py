'''Retire empty legacy tables without deleting historical records.'''

from alembic import op
import sqlalchemy as sa

revision = "b7c32e10d594"
down_revision = "f6a21d09c483"
branch_labels = None
depends_on = None

DROP_ORDER = (
    "consultation_medicines",
    "inventory_transactions",
    "medicine_dispensings",
    "knl_stage_medicine_use",
    "medicines",
)


def preflight(bind):
    if bind.dialect.name != "mysql":
        raise RuntimeError("MySQL connection required.")

    inspector = sa.inspect(bind)

    existing = set(inspector.get_table_names())

    legacy = [
        name for name in DROP_ORDER
        if name in existing
    ]

    quote = bind.dialect.identifier_preparer.quote

    # Complete all safety checks before executing any DDL.
    for table in legacy:
        count = bind.execute(
            sa.text(f"SELECT COUNT(*) FROM {quote(table)}")
        ).scalar_one()

        if count != 0:
            raise RuntimeError(
                f"Retirement blocked: {table} contains "
                f"{count} historical records."
            )

    foreign_keys = bind.execute(sa.text(
        "SELECT TABLE_SCHEMA, TABLE_NAME, REFERENCED_TABLE_NAME "
        "FROM information_schema.KEY_COLUMN_USAGE "
        "WHERE REFERENCED_TABLE_SCHEMA = DATABASE()"
    )).all()

    active_db = bind.execute(
        sa.text("SELECT DATABASE()")
    ).scalar_one()

    for schema, child, parent in foreign_keys:
        if parent not in legacy:
            continue

        if schema != active_db or child not in legacy:
            raise RuntimeError(
                f"External foreign key reference: {child} -> {parent}"
            )

        if DROP_ORDER.index(child) >= DROP_ORDER.index(parent):
            raise RuntimeError(
                f"Unexpected dependency order: {child} -> {parent}"
            )

    if legacy:
        if inspector.get_view_names():
            raise RuntimeError("Database views require review.")

        for catalog, column in (
            ("TRIGGERS", "TRIGGER_SCHEMA"),
            ("ROUTINES", "ROUTINE_SCHEMA"),
            ("EVENTS", "EVENT_SCHEMA"),
        ):
            count = bind.execute(sa.text(
                f"SELECT COUNT(*) FROM information_schema.{catalog} "
                f"WHERE {column} = DATABASE()"
            )).scalar_one()

            if count:
                raise RuntimeError(
                    f"{catalog} require dependency review."
                )

    return legacy


def upgrade():
    if op.get_context().as_sql:
        raise RuntimeError("Online migration required.")

    bind = op.get_bind()

    legacy = preflight(bind)

    for table in legacy:
        op.drop_table(table)


def downgrade():
    raise RuntimeError(
        "Retired features must not be recreated. "
        "Use an authorized verified backup recovery procedure."
    )
