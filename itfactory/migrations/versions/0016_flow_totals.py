"""2.2: totals of VM traffic, from the hit logs of Flow Network Security.

Adds flow_hour (by hour, the detail of each VM, kept 14 days by default) and flow_day (by day, kept 90 days): hits by
source and destination address, port, protocol, action and policy. Only the receiver it-factory-flows writes them.
They are neither backed up nor moved: the next hit logs count again. Nothing else changes.

Revision ID: 0016
Revises: 0015
"""

import sqlalchemy as sa
from alembic import op

revision = '0016'
down_revision = '0015'


def upgrade() -> None:
    for name in ("flow_hour", "flow_day"):
        op.create_table(
            name,
            sa.Column("at", sa.DateTime(timezone=True), primary_key=True),
            sa.Column("src", sa.String(45), primary_key=True),
            sa.Column("dst", sa.String(45), primary_key=True),
            sa.Column("port", sa.Integer(), primary_key=True),
            sa.Column("proto", sa.String(8), primary_key=True),
            sa.Column("action", sa.String(16), primary_key=True),
            sa.Column("policy", sa.String(128), primary_key=True),
            sa.Column("n", sa.BigInteger(), nullable=False, server_default="0"),
        )
        op.create_index(f"{name}_src", name, ["src", "at"])
        op.create_index(f"{name}_dst", name, ["dst", "at"])


def downgrade() -> None:
    for name in ("flow_day", "flow_hour"):
        op.drop_table(name)
