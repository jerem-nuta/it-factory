"""2.1: the name of a subnet on each cluster.

Adds subnet.aliases (JSON, an empty list by default): [{"name", "clname", "cl"}], the name Prism Central gives the same subnet
on each cluster, such as "vm-120" on anna and "prod-120" on vortirgen. Nothing else changes.

Revision ID: 0014
Revises: 0013
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = '0014'
down_revision = '0013'


def upgrade() -> None:
    op.add_column('subnet', sa.Column('aliases', JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")))


def downgrade() -> None:
    op.drop_column('subnet', 'aliases')
