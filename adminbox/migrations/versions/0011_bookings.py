"""1.5: cluster bookings.

Only a new table: nothing of 1.4 changes, so a 1.4 backup restores into 1.5 as it is.
The setting "booking" (which clusters can be booked, the longest booking, the deployment choices) is written the first time an admin changes it.

Revision ID: 0011
Revises: 0010
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = '0011'
down_revision = '0010'


def upgrade() -> None:
    op.create_table(
        'booking',
        sa.Column('id', sa.String(32), primary_key=True),
        sa.Column('who', sa.Text(), nullable=False, index=True),
        sa.Column('who_name', sa.LargeBinary(), nullable=False),
        sa.Column('clusters', JSONB(), nullable=False),
        sa.Column('start', sa.Date(), nullable=False, index=True),
        sa.Column('end', sa.Date(), nullable=False, index=True),
        sa.Column('what', sa.String(40), nullable=False),
        sa.Column('size', sa.String(5), nullable=False),
        sa.Column('cpu', sa.String(4), nullable=False),
        sa.Column('mem', sa.String(5), nullable=False),
        sa.Column('disk', sa.String(5), nullable=False),
        sa.Column('net', sa.String(4), nullable=False),
        sa.Column('net_text', sa.LargeBinary(), nullable=False),
        sa.Column('rep', sa.Boolean(), nullable=False),
        sa.Column('after', sa.String(5), nullable=False),
        sa.Column('why', sa.LargeBinary(), nullable=False),
        sa.Column('st', sa.String(9), nullable=False, index=True),
        sa.Column('by', sa.Text(), nullable=False),
        sa.Column('reason', sa.LargeBinary(), nullable=False),
        sa.Column('log', sa.LargeBinary(), nullable=False),
        sa.Column('at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('changed', sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table('booking')
