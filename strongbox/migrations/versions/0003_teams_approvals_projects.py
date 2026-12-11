"""teams, approvals, projects and subnet scans

Revision ID: 0003
Revises: 0002
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = '0003'
down_revision = '0002'


def upgrade() -> None:
    op.add_column('account', sa.Column('teams', JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")))
    op.add_column('account', sa.Column('approval', JSONB(), nullable=True))
    op.add_column('account', sa.Column('seen_note', sa.String(length=300), nullable=False, server_default=sa.text("''")))
    op.add_column('subnet', sa.Column('scan', JSONB(), nullable=True))
    op.add_column('person', sa.Column('prefs', JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")))
    for table, name in (('account', 'teams'), ('account', 'seen_note'), ('person', 'prefs')):
        op.alter_column(table, name, server_default=None)
    op.create_table('team',
        sa.Column('id', sa.String(length=32), nullable=False),
        sa.Column('name', sa.String(length=40), nullable=False),
        sa.Column('groups', JSONB(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('name')
    )
    op.create_table('access_request',
        sa.Column('id', sa.String(length=32), nullable=False),
        sa.Column('account_id', sa.String(length=32), nullable=False),
        sa.Column('who', sa.String(length=320), nullable=False),
        sa.Column('why', sa.String(length=200), nullable=False),
        sa.Column('hours', sa.Integer(), nullable=False),
        sa.Column('status', sa.String(length=10), nullable=False),
        sa.Column('by', sa.String(length=320), nullable=False),
        sa.Column('note', sa.String(length=200), nullable=False),
        sa.Column('how', sa.String(length=80), nullable=False),
        sa.Column('at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('until', sa.DateTime(timezone=True), nullable=True),
        sa.Column('seen', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['account_id'], ['account.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_access_request_account_id', 'access_request', ['account_id'])
    op.create_table('project',
        sa.Column('id', sa.String(length=32), nullable=False),
        sa.Column('title', sa.String(length=80), nullable=False),
        sa.Column('why', sa.String(length=300), nullable=False),
        sa.Column('owner_user', sa.String(length=320), nullable=False),
        sa.Column('owner_team', sa.String(length=32), nullable=False),
        sa.Column('admin', sa.String(length=320), nullable=False),
        sa.Column('start', sa.Date(), nullable=False),
        sa.Column('due', sa.Date(), nullable=False),
        sa.Column('status', sa.String(length=5), nullable=False),
        sa.Column('links', JSONB(), nullable=False),
        sa.Column('past', JSONB(), nullable=False),
        sa.Column('created', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_table('project_log',
        sa.Column('id', sa.String(length=32), nullable=False),
        sa.Column('project_id', sa.String(length=32), nullable=False),
        sa.Column('at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('by', sa.String(length=320), nullable=False),
        sa.Column('text', sa.String(length=300), nullable=False),
        sa.ForeignKeyConstraint(['project_id'], ['project.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_project_log_project_id', 'project_log', ['project_id'])
    for name, cols in (('project_link', [sa.Column('name', sa.String(length=80), nullable=False), sa.Column('url', sa.String(length=500), nullable=False)]),
                       ('project_file', [sa.Column('name', sa.String(length=200), nullable=False), sa.Column('size', sa.Integer(), nullable=False),
                                         sa.Column('data', sa.LargeBinary(), nullable=False)])):
        op.create_table(name,
            sa.Column('id', sa.String(length=32), nullable=False),
            sa.Column('project_id', sa.String(length=32), nullable=False),
            *cols,
            sa.Column('by', sa.String(length=320), nullable=False),
            sa.Column('at', sa.DateTime(timezone=True), nullable=False),
            sa.ForeignKeyConstraint(['project_id'], ['project.id'], ondelete='CASCADE'),
            sa.PrimaryKeyConstraint('id')
        )
        op.create_index(f'ix_{name}_project_id', name, ['project_id'])
    op.create_table('project_request',
        sa.Column('id', sa.String(length=32), nullable=False),
        sa.Column('who', sa.String(length=320), nullable=False),
        sa.Column('title', sa.String(length=80), nullable=False),
        sa.Column('why', sa.String(length=300), nullable=False),
        sa.Column('start', sa.Date(), nullable=False),
        sa.Column('due', sa.Date(), nullable=False),
        sa.Column('links', JSONB(), nullable=False),
        sa.Column('status', sa.String(length=10), nullable=False),
        sa.Column('by', sa.String(length=320), nullable=False),
        sa.Column('note', sa.String(length=200), nullable=False),
        sa.Column('project_id', sa.String(length=32), nullable=False),
        sa.Column('at', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('id')
    )


def downgrade() -> None:
    for name in ('project_request', 'project_file', 'project_link', 'project_log', 'project', 'access_request', 'team'):
        op.drop_table(name)
    op.drop_column('person', 'prefs')
    op.drop_column('subnet', 'scan')
    for name in ('seen_note', 'approval', 'teams'):
        op.drop_column('account', name)
