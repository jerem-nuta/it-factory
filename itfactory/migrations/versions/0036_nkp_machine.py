"""2.7d: nkp_machine, the Linux VMs where the program nkp runs (Jerem, 24 December 2026, 08:41: "the setup of remote node for nkp cli instead of
on the server"; 09:00: "Is it possible to have multiple nkp cli box").

Revision ID: 0036
Revises: 0035
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0036"
down_revision = "0035"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "nkp_machine", sa.Column("id", sa.String(32), primary_key=True), sa.Column("name", sa.String(80), nullable=False, unique=True), sa.Column("host", sa.String(253), nullable=False),
        sa.Column("port", sa.Integer, nullable=False), sa.Column("user", sa.String(40), nullable=False), sa.Column("fp", sa.String(100), nullable=False), sa.Column("key", sa.LargeBinary, nullable=False),
        sa.Column("pcs", JSONB, nullable=False), sa.Column("st", sa.String(8), nullable=False, index=True), sa.Column("meta", JSONB, nullable=False), sa.Column("job", sa.String(32), nullable=False),
        sa.Column("job_title", sa.String(300), nullable=False), sa.Column("lease", sa.DateTime(timezone=True)), sa.Column("by", sa.Text, nullable=False), sa.Column("at", sa.DateTime(timezone=True), nullable=False))


def downgrade() -> None:
    op.drop_table("nkp_machine")
