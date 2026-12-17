"""2.3c: the map of the whole company: places (regions, sites, rooms, rows, racks), the lines between them, and where each component is.

Adds the tables place and place_link, and to element: place, u, uh and team. Nothing is renamed or dropped: a 2.3b database opens
with every component unplaced, and the map draws its sites from the regions of the Prism Centrals until an admin types the places.

Revision ID: 0021
Revises: 0020
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = '0021'
down_revision = '0020'


def upgrade() -> None:
    op.create_table(
        'place',
        sa.Column('id', sa.String(32), primary_key=True),
        sa.Column('kind', sa.String(8), nullable=False),
        sa.Column('name', sa.String(80), nullable=False),
        sa.Column('parent', sa.String(32), nullable=False, server_default=''),
        sa.Column('meta', JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column('sort', sa.Integer(), nullable=False, server_default='0'),
    )
    op.create_index('place_parent', 'place', ['parent'])
    op.create_table(
        'place_link',
        sa.Column('id', sa.String(32), primary_key=True),
        sa.Column('a', sa.String(32), nullable=False),
        sa.Column('b', sa.String(32), nullable=False),
        sa.Column('kind', sa.String(10), nullable=False, server_default='dedicated'),
        sa.Column('provider', sa.String(80), nullable=False, server_default=''),
        sa.Column('bw', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('lat', sa.Float(), nullable=True),
        sa.Column('use', sa.Integer(), nullable=True),
        sa.Column('pair', sa.String(40), nullable=False, server_default=''),
        sa.Column('a_dev', sa.String(32), nullable=False, server_default=''),
        sa.Column('b_dev', sa.String(32), nullable=False, server_default=''),
        sa.Column('note', sa.String(200), nullable=False, server_default=''),
    )
    op.add_column('element', sa.Column('place', sa.String(32), nullable=False, server_default=''))
    op.add_column('element', sa.Column('u', sa.Integer(), nullable=True))
    op.add_column('element', sa.Column('uh', sa.Integer(), nullable=False, server_default='1'))
    op.add_column('element', sa.Column('team', sa.String(32), nullable=False, server_default=''))


def downgrade() -> None:
    for c in ('team', 'uh', 'u', 'place'):
        op.drop_column('element', c)
    op.drop_table('place_link')
    op.drop_index('place_parent', 'place')
    op.drop_table('place')
