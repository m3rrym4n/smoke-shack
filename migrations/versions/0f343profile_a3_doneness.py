"""add doneness fields to profiles

Revision ID: 0f343profile
Revises: f5c8d2a9146e
"""

import sqlalchemy as sa
from alembic import op

revision = "0f343profile"
down_revision = "f5c8d2a9146e"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("profiles", sa.Column("rate_table", sa.String(), nullable=True))
    op.add_column(
        "profiles",
        sa.Column("done_target", sa.Float(), server_default=sa.text("100.0"), nullable=False),
    )
    op.add_column("profiles", sa.Column("model_params", sa.JSON(), nullable=True))


def downgrade():
    op.drop_column("profiles", "model_params")
    op.drop_column("profiles", "done_target")
    op.drop_column("profiles", "rate_table")
