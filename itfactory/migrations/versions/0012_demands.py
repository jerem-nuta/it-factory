"""1.9: IT demands.

Two new tables, demand_form and demand. Nothing of 1.8 changes, so a 1.8 backup restores into 1.9 as it is.

Revision ID: 0012
Revises: 0011
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = '0012'
down_revision = '0011'


def upgrade() -> None:
    op.create_table(
        'demand_form',
        sa.Column('id', sa.String(32), primary_key=True),
        sa.Column('name', sa.String(80), nullable=False, unique=True),
        sa.Column('cat', sa.String(40), nullable=False),
        sa.Column('descr', sa.String(300), nullable=False),
        sa.Column('icon', sa.String(12), nullable=False),
        sa.Column('fields', JSONB(), nullable=False),
        sa.Column('who', JSONB(), nullable=False),
        sa.Column('approve', sa.Boolean(), nullable=False),
        sa.Column('team', sa.String(32), nullable=False),
        sa.Column('time', sa.String(40), nullable=False),
        sa.Column('live', JSONB(), nullable=True),
        sa.Column('on', sa.Boolean(), nullable=False),
        sa.Column('offers', sa.LargeBinary(), nullable=False),
        sa.Column('by', sa.Text(), nullable=False),
        sa.Column('at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('changed', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        'demand',
        sa.Column('id', sa.String(32), primary_key=True),
        sa.Column('num', sa.Integer(), nullable=False, unique=True),
        sa.Column('form_id', sa.String(32), nullable=False, index=True),
        sa.Column('form_name', sa.String(80), nullable=False),
        sa.Column('icon', sa.String(12), nullable=False),
        sa.Column('who', sa.Text(), nullable=False, index=True),
        sa.Column('who_name', sa.LargeBinary(), nullable=False),
        sa.Column('answers', sa.LargeBinary(), nullable=False),
        sa.Column('needed', sa.Date(), nullable=True),
        sa.Column('project', sa.String(32), nullable=False),
        sa.Column('approve', sa.Boolean(), nullable=False),
        sa.Column('team', sa.String(32), nullable=False, index=True),
        sa.Column('tname', sa.String(40), nullable=False),
        sa.Column('st', sa.String(9), nullable=False, index=True),
        sa.Column('mgr', sa.Text(), nullable=False),
        sa.Column('taker', sa.Text(), nullable=False),
        sa.Column('reason', sa.LargeBinary(), nullable=False),
        sa.Column('log', sa.LargeBinary(), nullable=False),
        sa.Column('at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('changed', sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table('demand')
    op.drop_table('demand_form')
