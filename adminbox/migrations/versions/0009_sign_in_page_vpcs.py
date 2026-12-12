"""1.3: the picture and the logo of the sign-in page; VPCs and Tier-1 gateways, and the external networks they use.

Only new tables: nothing of 1.2 changes, so a 1.2 backup restores into 1.3 as it is.

Revision ID: 0009
Revises: 0008
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = '0009'
down_revision = '0008'


def upgrade() -> None:
    op.create_table(
        'look_file',
        sa.Column('kind', sa.String(8), primary_key=True),
        sa.Column('type', sa.String(20), nullable=False),
        sa.Column('data', sa.LargeBinary(), nullable=False),
        sa.Column('hash', sa.String(16), nullable=False),
        sa.Column('name', sa.String(200), nullable=False),
        sa.Column('width', sa.Integer(), nullable=False),
        sa.Column('height', sa.Integer(), nullable=False),
        sa.Column('changed', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        'vpc_external',
        sa.Column('id', sa.String(32), primary_key=True),
        sa.Column('name', sa.String(63), nullable=False, unique=True),
        sa.Column('cidr', sa.String(18), nullable=False),
        sa.Column('vlan', sa.String(4), nullable=False),
        sa.Column('nat', sa.Boolean(), nullable=False),
        sa.Column('changed', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        'vpc',
        sa.Column('id', sa.String(32), primary_key=True),
        sa.Column('name', sa.String(63), nullable=False, unique=True),
        sa.Column('platform', sa.String(8), nullable=False),
        sa.Column('mode', sa.String(5), nullable=False),
        sa.Column('external', sa.String(32), nullable=False),
        sa.Column('tier0', sa.String(63), nullable=False),
        sa.Column('subnets', JSONB(), nullable=False),
        sa.Column('fips', JSONB(), nullable=False),
        sa.Column('bgp', JSONB(), nullable=False),
        sa.Column('changed', sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table('vpc')
    op.drop_table('vpc_external')
    op.drop_table('look_file')
