"""components made by New cluster (1.1): what each address is for, the address ranges they own (a load balancer pool),
the networks used inside them (pods, services), and how they were made (platform, distribution, network plugin)

The columns keep their default, so a backup made before 1.1 restores without them.

Revision ID: 0007
Revises: 0006
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = '0007'
down_revision = '0006'


def upgrade() -> None:
    op.add_column('element', sa.Column('roles', JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")))
    op.add_column('element', sa.Column('ranges', JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")))
    op.add_column('element', sa.Column('nets', JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")))
    op.add_column('element', sa.Column('meta', JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")))


def downgrade() -> None:
    for name in ('meta', 'nets', 'ranges', 'roles'):
        op.drop_column('element', name)
