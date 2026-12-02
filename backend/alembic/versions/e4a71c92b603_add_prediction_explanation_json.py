from alembic import op
import sqlalchemy as sa

revision = "e4a71c92b603"
down_revision = "d7e5c4a29f31"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "disease_prediction_logs",
        sa.Column(
            "explanation",
            sa.JSON(),
            nullable=True
        )
    )


def downgrade():
    op.drop_column(
        "disease_prediction_logs",
        "explanation"
    )
