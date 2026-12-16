"""2.2: AD passwords (expiry, my AD password, reset by IT demand, rotation of vault accounts).

Adds, with defaults, so a 2.1 or older database opens unchanged:
- demand.handout: the new password of a reset, encrypted, shown once to the person who asked, removed after 24 hours;
- account.rotate ({}): rotation in AD of a vault account: {"on", "every", "day", "from", "to", "seen", "mode", "dn", "b", "used", "runs", ...};
  no secret in it;
- account.pending: a new password made for a rotation, encrypted, kept until AD has it and the applications are checked;
- the table app_token: tokens of applications that read a password from IT Factory (only a hash of each token is kept).

Revision ID: 0018
Revises: 0017
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = '0018'
down_revision = '0017'


def upgrade() -> None:
    op.add_column('demand', sa.Column('handout', sa.LargeBinary(), nullable=True))
    op.add_column('account', sa.Column('rotate', JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")))
    op.add_column('account', sa.Column('pending', sa.LargeBinary(), nullable=True))
    op.create_table(
        'app_token',
        sa.Column('id', sa.String(32), primary_key=True),
        sa.Column('name', sa.String(60), nullable=False, unique=True),
        sa.Column('hash', sa.String(64), nullable=False, unique=True),
        sa.Column('accounts', JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column('cidrs', JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column('ends', sa.Date(), nullable=True),
        sa.Column('last', JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column('by', sa.Text(), nullable=False, server_default=''),
        sa.Column('at', sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table('app_token')
    op.drop_column('account', 'pending')
    op.drop_column('account', 'rotate')
    op.drop_column('demand', 'handout')
