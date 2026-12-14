"""1.9b: automation of IT demands.

Adds demand_form.auto and demand.auto (JSON, empty by default) and demand.runs (encrypted, empty). Nothing else
changes, so a 1.9a backup restores into 1.9b as it is.

Revision ID: 0013
Revises: 0012
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = '0013'
down_revision = '0012'


def upgrade() -> None:
    op.add_column('demand_form', sa.Column('auto', JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")))
    op.add_column('demand', sa.Column('auto', JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")))
    op.add_column('demand', sa.Column('runs', sa.LargeBinary(), nullable=True))


def downgrade() -> None:
    op.drop_column('demand', 'runs')
    op.drop_column('demand', 'auto')
    op.drop_column('demand_form', 'auto')
