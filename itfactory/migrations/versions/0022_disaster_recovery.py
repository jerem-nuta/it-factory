"""2.3c: Disaster recovery: requests about recovery plans, and where a subnet recovers.

Adds the table dr_request and the column subnet.recovers. Nothing is renamed or dropped.

Revision ID: 0022
Revises: 0021
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = '0022'
down_revision = '0021'


def upgrade() -> None:
    op.add_column('subnet', sa.Column('recovers', JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")))
    op.create_table(
        'dr_request',
        sa.Column('id', sa.String(32), primary_key=True),
        sa.Column('num', sa.Integer(), nullable=False, unique=True),
        sa.Column('kind', sa.String(4), nullable=False),
        sa.Column('who', sa.Text(), nullable=False),
        sa.Column('who_name', sa.LargeBinary(), nullable=False),
        sa.Column('plan', sa.String(80), nullable=False),
        sa.Column('plan_id', sa.String(64), nullable=False, server_default=''),
        sa.Column('pc', sa.String(32), nullable=False),
        sa.Column('to_pc', sa.String(32), nullable=False, server_default=''),
        sa.Column('to_cls', JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column('cat', JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column('vms', JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column('order', sa.String(5), nullable=False, server_default='tier'),
        sa.Column('tests', sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column('policy', sa.String(80), nullable=False, server_default=''),
        sa.Column('why', sa.LargeBinary(), nullable=False),
        sa.Column('st', sa.String(9), nullable=False, server_default='wait'),
        sa.Column('by', sa.Text(), nullable=False),
        sa.Column('reason', sa.LargeBinary(), nullable=False),
        sa.Column('steps', JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column('at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('changed', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index('ix_dr_request_who', 'dr_request', ['who'])
    op.create_index('ix_dr_request_st', 'dr_request', ['st'])


def downgrade() -> None:
    op.drop_table('dr_request')
    op.drop_column('subnet', 'recovers')
