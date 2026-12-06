"""Reconcile active patient and disease metadata without deleting records.

Online-only, additive migration; safe when legacy installations already have
some of the columns. Unknown pre-existing disease classifications are held
as sensitive until a qualified administrator verifies the disease master.
"""
from alembic import op
import sqlalchemy as sa

revision = "f6a21d09c483"
down_revision = "e4a71c92b603"
branch_labels = None
depends_on = None

TARGETS = ("ARI", "ILI", "DENGUE", "DIARRHEA_GASTROENTERITIS")


def upgrade():
    bind = op.get_bind()
    def columns(table):
        return {c["name"] for c in sa.inspect(bind).get_columns(table)}

    patient_columns = columns("patients")
    for name, size in (("suffix", 20), ("barangay", 150), ("city", 150)):
        if name not in patient_columns:
            op.add_column("patients", sa.Column(name, sa.String(size), nullable=True))

    disease_columns = columns("diseases")
    for name, typ, default in (
        ("transmission_type", sa.String(100), None),
        ("is_communicable", sa.Boolean(), sa.false()),
        ("is_reportable", sa.Boolean(), sa.false()),
        ("is_sensitive", sa.Boolean(), sa.true()),
        ("privacy_category", sa.String(50), sa.text("'REVIEW_REQUIRED'")),
    ):
        if name not in disease_columns:
            op.add_column("diseases", sa.Column(name, typ, nullable=default is None, server_default=default))

    d = sa.table("diseases", sa.column("code"), sa.column("is_sensitive", sa.Boolean()),
                 sa.column("privacy_category"), sa.column("is_communicable", sa.Boolean()))
    # Only the four approved non-sensitive surveillance codes may be classified
    # as standard automatically, and only when no prior privacy metadata exists.
    if "is_sensitive" not in disease_columns and "privacy_category" not in disease_columns:
        bind.execute(d.update().where(d.c.code.in_(TARGETS)).values(is_sensitive=False, privacy_category="STANDARD"))
    elif "is_sensitive" not in disease_columns:
        bind.execute(d.update().where(d.c.code.in_(TARGETS), d.c.privacy_category == "STANDARD").values(is_sensitive=False))
    elif "privacy_category" not in disease_columns:
        bind.execute(d.update().where(d.c.is_sensitive.is_(False)).values(privacy_category="STANDARD"))
    if "is_communicable" not in disease_columns:
        bind.execute(d.update().where(d.c.code.in_(TARGETS)).values(is_communicable=True))


def downgrade():
    # Existing installations may have owned these columns before migration.
    # Never delete them or patient information automatically on downgrade.
    raise RuntimeError("Non-destructive migration: restore a verified pre-upgrade backup to roll back.")
