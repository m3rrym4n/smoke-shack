"""add cook result rating fields

Revision ID: 5d1e2f3a4b6c
Revises: 0f343profile
"""

import sqlalchemy as sa
from alembic import op


revision = "5d1e2f3a4b6c"
down_revision = "0f343profile"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("cooks", sa.Column("result", sa.String(length=20), nullable=True))
    op.add_column("cooks", sa.Column("result_rated_at", sa.String(length=32), nullable=True))
    op.add_column("cooks", sa.Column("result_doneness_pct", sa.Float(), nullable=True))
    op.add_column("cooks", sa.Column("result_target", sa.Float(), nullable=True))


def downgrade() -> None:
    op.drop_column("cooks", "result_target")
    op.drop_column("cooks", "result_doneness_pct")
    op.drop_column("cooks", "result_rated_at")
    op.drop_column("cooks", "result")
