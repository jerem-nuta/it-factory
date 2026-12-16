"""2.2: Cluster booking with deployment.

Adds, with defaults, so a 2.1 or older database opens unchanged:
- the table cluster_def: the clusters that can be booked and deployed, with their nodes, addresses and vault account ids;
- booking.dep: for a booking of such a cluster, its runs (deploy, end) and what they made, encrypted; no password in it.

Revision ID: 0019
Revises: 0018
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = '0019'
down_revision = '0018'


def upgrade() -> None:
    op.create_table(
        'cluster_def',
        sa.Column('id', sa.String(32), primary_key=True),
        sa.Column('name', sa.String(40), nullable=False, unique=True),
        sa.Column('where', sa.String(80), nullable=False, server_default=''),
        sa.Column('model', sa.String(40), nullable=False, server_default=''),
        sa.Column('n', sa.Integer(), nullable=False, server_default='3'),
        sa.Column('rf', sa.Integer(), nullable=False, server_default='2'),
        sa.Column('aos', sa.String(30), nullable=False, server_default=''),
        sa.Column('ahv', sa.String(30), nullable=False, server_default=''),
        sa.Column('aos_file', sa.String(200), nullable=False, server_default=''),
        sa.Column('ahv_file', sa.String(200), nullable=False, server_default=''),
        sa.Column('meth', sa.String(3), nullable=False, server_default='fnd'),
        sa.Column('serial', sa.String(40), nullable=False, server_default=''),
        sa.Column('subnet_id', sa.String(32), nullable=False, server_default=''),
        sa.Column('host0', sa.String(15), nullable=False, server_default=''),
        sa.Column('cvm0', sa.String(15), nullable=False, server_default=''),
        sa.Column('ipmi0', sa.String(15), nullable=False, server_default=''),
        sa.Column('vip', sa.String(15), nullable=False, server_default=''),
        sa.Column('dsip', sa.String(15), nullable=False, server_default=''),
        sa.Column('ipmi_user', sa.String(32), nullable=False, server_default='ADMIN'),
        sa.Column('ipmi_mode', sa.String(4), nullable=False, server_default='same'),
        sa.Column('ipmi_acc', sa.String(32), nullable=False, server_default=''),
        sa.Column('ipmi_per', JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column('ipmi_rotate', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('adm', sa.String(3), nullable=False, server_default='gen'),
        sa.Column('adm_acc', sa.String(32), nullable=False, server_default=''),
        sa.Column('pc', sa.String(32), nullable=False, server_default=''),
        sa.Column('dns', JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column('ntp', JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column('domain', sa.String(200), nullable=False, server_default=''),
        sa.Column('kept', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('pins', JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column('at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('changed', sa.DateTime(timezone=True), nullable=False),
    )
    op.add_column('booking', sa.Column('dep', sa.LargeBinary(), nullable=True))


def downgrade() -> None:
    op.drop_column('booking', 'dep')
    op.drop_table('cluster_def')
