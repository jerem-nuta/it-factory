"""1.2: phone codes (TOTP), sign-in numbers for Logs and monitoring, a right password waiting for its code,
and the ways into a component (web page, SSH, RDP...).

The new column keeps its default, so a backup made before 1.2 restores without it.

Revision ID: 0008
Revises: 0007
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = '0008'
down_revision = '0007'


def upgrade() -> None:
    op.add_column('element', sa.Column('access', JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")))
    op.create_table(
        'person_code',
        sa.Column('person', sa.Text(), primary_key=True),
        sa.Column('secret', sa.LargeBinary()),
        sa.Column('next', sa.LargeBinary()),
        sa.Column('on', sa.Boolean(), nullable=False),
        sa.Column('last_step', sa.BigInteger(), nullable=False),
        sa.Column('recovery', JSONB(), nullable=False),
        sa.Column('changed', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        'pending_sign_in',
        sa.Column('token', sa.String(64), primary_key=True),
        sa.Column('person', sa.Text(), nullable=False),
        sa.Column('name', sa.LargeBinary(), nullable=False),
        sa.Column('attempt', sa.Text(), nullable=False),
        sa.Column('dir_id', sa.String(32), nullable=False),
        sa.Column('groups', JSONB(), nullable=False),
        sa.Column('way', sa.String(16), nullable=False),
        sa.Column('secret', sa.LargeBinary()),
        sa.Column('tries', sa.Integer(), nullable=False),
        sa.Column('created', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        'sign_in_count',
        sa.Column('person', sa.Text(), primary_key=True),
        sa.Column('way', sa.String(16), primary_key=True),
        sa.Column('result', sa.String(20), primary_key=True),
        sa.Column('n', sa.BigInteger(), nullable=False),
        sa.Column('last', sa.DateTime(timezone=True), nullable=False),
        sa.Column('ip', sa.String(64), nullable=False),
    )


def downgrade() -> None:
    op.drop_table('sign_in_count')
    op.drop_table('pending_sign_in')
    op.drop_table('person_code')
    op.drop_column('element', 'access')
