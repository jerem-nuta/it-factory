"""2.3c: the Business view: a request for a project may be a business use case.

Adds the column project_request.use (who uses it, how long it may stop, how much recent work may be lost, environments). Nothing is
renamed or dropped.

Revision ID: 0023
Revises: 0022
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = '0023'
down_revision = '0022'


def upgrade() -> None:
    op.add_column('project_request', sa.Column('use', JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")))


def downgrade() -> None:
    op.drop_column('project_request', 'use')
