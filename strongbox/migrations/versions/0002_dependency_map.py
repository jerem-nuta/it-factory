"""dependency map

Revision ID: 0002
Revises: 0001
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = '0002'
down_revision = '0001'


def upgrade() -> None:
    # The clusters and applications that subnets already use become the first components of the map.
    for name, kind, first in (
        ('descr', sa.String(length=300), sa.text("''")),
        ('env', sa.String(length=40), sa.text("''")),
        ('fqdns', JSONB(), sa.text("'[]'::jsonb")),
        ('ips', JSONB(), sa.text("'[]'::jsonb")),
        ('restricted', sa.Boolean(), sa.false()),
        ('everything', sa.String(length=5), sa.text("''")),
    ):
        op.add_column('element', sa.Column(name, kind, nullable=False, server_default=first))
        op.alter_column('element', name, server_default=None)
    op.create_table('dependency',
        sa.Column('element_id', sa.String(length=32), nullable=False),
        sa.Column('needs_id', sa.String(length=32), nullable=False),
        sa.Column('kind', sa.String(length=5), nullable=False),
        sa.ForeignKeyConstraint(['element_id'], ['element.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['needs_id'], ['element.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('element_id', 'needs_id')
    )
