"""projects: objective, critical mark and due date, documents and links sent with a request, requests to move a due date

Revision ID: 0005
Revises: 0004

The Manager right needs no change of tables: it is one more value of group_right.right.
"""

import sqlalchemy as sa
from alembic import op

revision = '0005'
down_revision = '0004'


def upgrade() -> None:
    op.add_column('project', sa.Column('objective', sa.Text(), nullable=False, server_default=''))
    op.add_column('project', sa.Column('critical', sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column('project', sa.Column('firm', sa.Date(), nullable=True))
    op.add_column('project_request', sa.Column('objective', sa.Text(), nullable=False, server_default=''))
    op.add_column('project_request', sa.Column('urls', sa.LargeBinary(), nullable=True))  # encrypted; empty means no link
    for table, name in (('project', 'objective'), ('project', 'critical'), ('project_request', 'objective')):
        op.alter_column(table, name, server_default=None)
    op.create_table('project_request_file',
        sa.Column('id', sa.String(length=32), nullable=False),
        sa.Column('request_id', sa.String(length=32), nullable=False),
        sa.Column('name', sa.LargeBinary(), nullable=False),
        sa.Column('size', sa.Integer(), nullable=False),
        sa.Column('data', sa.LargeBinary(), nullable=False),
        sa.Column('at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['request_id'], ['project_request.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'))
    op.create_index('ix_project_request_file_request_id', 'project_request_file', ['request_id'])
    op.create_table('due_request',
        sa.Column('id', sa.String(length=32), nullable=False),
        sa.Column('project_id', sa.String(length=32), nullable=False),
        sa.Column('who', sa.Text(), nullable=False),
        sa.Column('old', sa.Date(), nullable=False),
        sa.Column('new', sa.Date(), nullable=False),
        sa.Column('why', sa.LargeBinary(), nullable=False),
        sa.Column('status', sa.String(length=10), nullable=False),
        sa.Column('by', sa.Text(), nullable=False),
        sa.Column('note', sa.LargeBinary(), nullable=False),
        sa.Column('at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['project_id'], ['project.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'))
    op.create_index('ix_due_request_project_id', 'due_request', ['project_id'])


def downgrade() -> None:
    op.drop_table('due_request')
    op.drop_table('project_request_file')
    op.drop_column('project_request', 'urls')
    op.drop_column('project_request', 'objective')
    op.drop_column('project', 'firm')
    op.drop_column('project', 'critical')
    op.drop_column('project', 'objective')
