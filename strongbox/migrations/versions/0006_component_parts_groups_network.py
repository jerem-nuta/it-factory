"""components: the one they belong to (a node in its cluster), groups they need some of (2 of 3 CVMs), and their network (vswitches, bonds, NICs, switch ports)

Revision ID: 0006
Revises: 0005
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = '0006'
down_revision = '0005'


def upgrade() -> None:
    op.add_column('element', sa.Column('part', sa.String(length=32), nullable=True))
    op.add_column('element', sa.Column('groups', JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")))
    op.add_column('element', sa.Column('net', JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")))
    for name in ('groups', 'net'):
        op.alter_column('element', name, server_default=None)


def downgrade() -> None:
    for name in ('net', 'groups'):
        op.drop_column('element', name)
    op.drop_column('element', 'part')
