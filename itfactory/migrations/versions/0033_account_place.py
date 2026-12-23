"""2.7a: account_place (an account shown on an application, a component or a whole environment). Only adds.

Revision ID: 0033
Revises: 0032
"""

import sqlalchemy as sa
from alembic import op

revision = "0033"
down_revision = "0032"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "account_place", sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("account_id", sa.String(32), sa.ForeignKey("account.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("element_id", sa.String(32), sa.ForeignKey("element.id", ondelete="CASCADE"), index=True),
        sa.Column("env", sa.String(40), nullable=False, server_default=""), sa.UniqueConstraint("account_id", "element_id", "env", name="uq_account_place"))


def downgrade() -> None:
    op.drop_table("account_place")
