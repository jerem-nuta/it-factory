"""2.2: subnets handed out from the free ones (Ask for a subnet).

Adds, with defaults, so a 2.1 or older database opens unchanged:
- subnet.free (false): ready to be given through Ask for a subnet;
- subnet.free_at: when it was marked free;
- subnet.stretch ({}): {"on", "how" (fvn or fabric), "sites": [{"region", "cls": [cluster ids]}]}, a subnet on two sites;
- subnet.given ({}): to whom and by which demand it was given: {"demand", "num", "to", "at", "by"};
- demand.ask ({}): what an Ask for a subnet demand asks, in a form the team's choice is computed from:
  {"env", "st", "sites": [{"region", "cls"}], "n", "ip", "given"}. The text people wrote stays in the encrypted answers.

Revision ID: 0017
Revises: 0016
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = '0017'
down_revision = '0016'


def upgrade() -> None:
    op.add_column('subnet', sa.Column('free', sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column('subnet', sa.Column('free_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('subnet', sa.Column('stretch', JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")))
    op.add_column('subnet', sa.Column('given', JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")))
    op.add_column('demand', sa.Column('ask', JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")))


def downgrade() -> None:
    op.drop_column('demand', 'ask')
    for col in ('given', 'stretch', 'free_at', 'free'):
        op.drop_column('subnet', col)
