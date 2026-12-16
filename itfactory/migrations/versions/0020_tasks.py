"""2.3: long jobs kept in the database, with a lease, so several servers share them safely; the Maintenance view.

Also session.code (the sign-in passed a phone code) and local_account (named local accounts of maintenance admins).

Adds the tables task and relay_file (update files on their way to one server): a 2.2 database opens unchanged.
Their rows are temporary (not in backups or moves).

Revision ID: 0020
Revises: 0019
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = '0020'
down_revision = '0019'


def upgrade() -> None:
    op.create_table(
        'task',
        sa.Column('id', sa.String(32), primary_key=True),
        sa.Column('kind', sa.String(20), nullable=False),
        sa.Column('ref', sa.String(64), nullable=False, server_default=''),
        sa.Column('title', sa.String(200), nullable=False, server_default=''),
        sa.Column('server', sa.String(80), nullable=False, server_default=''),
        sa.Column('state', sa.String(10), nullable=False, server_default='running'),
        sa.Column('step', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('steps', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('step_name', sa.String(200), nullable=False, server_default=''),
        sa.Column('done', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('total', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('by', sa.Text(), nullable=False),
        sa.Column('by_name', sa.LargeBinary(), nullable=False),
        sa.Column('see', sa.String(10), nullable=False, server_default='admin'),
        sa.Column('args', JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column('stop', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('detail', sa.String(600), nullable=False, server_default=''),
        sa.Column('started', sa.DateTime(timezone=True), nullable=False),
        sa.Column('beat', sa.DateTime(timezone=True), nullable=False),
        sa.Column('ended', sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index('task_state_beat', 'task', ['state', 'beat'])
    op.create_index('task_kind_ref', 'task', ['kind', 'ref'])
    op.add_column('session', sa.Column('code', sa.Boolean(), nullable=False, server_default=sa.false()))
    op.create_table(
        'local_account',
        sa.Column('name', sa.String(32), primary_key=True),
        sa.Column('hash', sa.String(200), nullable=False),
        sa.Column('on', sa.Boolean(), nullable=False),
        sa.Column('by', sa.Text(), nullable=False),
        sa.Column('at', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        'relay_file',
        sa.Column('id', sa.String(32), primary_key=True),
        sa.Column('data', sa.LargeBinary(), nullable=False),
        sa.Column('at', sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table('local_account')
    op.drop_column('session', 'code')
    op.drop_table('relay_file')
    op.drop_table('task')
