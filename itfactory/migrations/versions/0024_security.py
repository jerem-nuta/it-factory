"""2.4a: Security, the protections IT Factory reads (Jerem, 17 December 13:40 and 14:06).

Adds the security model, with room for every source: sec_source, sec_policy, sec_rule, sec_group, sec_member, sec_workload and
sec_change. Nutanix Flow fills it in 2.4a; Kubernetes in 2.4c; NSX and the clouds in 2.6. Nothing is renamed or dropped.

Revision ID: 0024
Revises: 0023
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = '0024'
down_revision = '0023'

J = lambda d: sa.text(f"'{d}'::jsonb")  # noqa: E731


def upgrade() -> None:
    when = sa.DateTime(timezone=True)
    op.create_table('sec_source', sa.Column('id', sa.String(32), primary_key=True), sa.Column('kind', sa.String(12), nullable=False),
                    sa.Column('ref', sa.String(32), nullable=False, server_default=''), sa.Column('name', sa.String(80), nullable=False),
                    sa.Column('at', when), sa.Column('took', sa.Float()), sa.Column('calls', sa.Integer()),
                    sa.Column('found', JSONB(), nullable=False, server_default=J('{}')), sa.Column('meta', JSONB(), nullable=False, server_default=J('{}')))
    op.create_index('sec_source_ref', 'sec_source', ['kind', 'ref'])
    op.create_table('sec_policy', sa.Column('id', sa.String(32), primary_key=True), sa.Column('source', sa.String(32), nullable=False),
                    sa.Column('ext', sa.String(64), nullable=False, server_default=''), sa.Column('name', sa.String(120), nullable=False),
                    sa.Column('kind', sa.String(12), nullable=False), sa.Column('mode', sa.String(10), nullable=False),
                    sa.Column('secures', JSONB(), nullable=False, server_default=J('[]')), sa.Column('meta', JSONB(), nullable=False, server_default=J('{}')),
                    sa.Column('first', when, nullable=False, server_default=sa.text('now()')), sa.Column('since', when, nullable=False, server_default=sa.text('now()')),
                    sa.Column('changed', when, nullable=False, server_default=sa.text('now()')))
    op.create_index('sec_policy_source', 'sec_policy', ['source'])
    op.create_table('sec_rule', sa.Column('id', sa.String(32), primary_key=True), sa.Column('policy', sa.String(32), nullable=False),
                    sa.Column('source', sa.String(32), nullable=False), sa.Column('n', sa.Integer(), nullable=False, server_default='0'),
                    sa.Column('dir', sa.String(10), nullable=False), sa.Column('tier', JSONB(), nullable=False, server_default=J('[]')),
                    sa.Column('src', JSONB(), nullable=False, server_default=J('[]')), sa.Column('dst', JSONB(), nullable=False, server_default=J('[]')),
                    sa.Column('ports', JSONB(), nullable=False, server_default=J('[]')), sa.Column('action', sa.String(6), nullable=False, server_default='allow'),
                    sa.Column('meta', JSONB(), nullable=False, server_default=J('{}')))
    op.create_index('sec_rule_policy', 'sec_rule', ['policy'])
    op.create_index('sec_rule_source', 'sec_rule', ['source'])
    op.create_table('sec_group', sa.Column('id', sa.String(32), primary_key=True), sa.Column('source', sa.String(32), nullable=False),
                    sa.Column('ext', sa.String(64), nullable=False, server_default=''), sa.Column('kind', sa.String(10), nullable=False),
                    sa.Column('name', sa.String(160), nullable=False), sa.Column('items', JSONB(), nullable=False, server_default=J('[]')))
    op.create_index('sec_group_source', 'sec_group', ['source'])
    op.create_table('sec_member', sa.Column('grp', sa.String(32), primary_key=True), sa.Column('wl', sa.String(32), primary_key=True),
                    sa.Column('source', sa.String(32), nullable=False))
    op.create_index('ix_sec_member_source', 'sec_member', ['source'])
    op.create_table('sec_workload', sa.Column('id', sa.String(32), primary_key=True), sa.Column('source', sa.String(32), nullable=False),
                    sa.Column('ext', sa.String(64), nullable=False, server_default=''), sa.Column('kind', sa.String(10), nullable=False, server_default='vm'),
                    sa.Column('name', sa.String(120), nullable=False), sa.Column('addrs', JSONB(), nullable=False, server_default=J('[]')),
                    sa.Column('labels', JSONB(), nullable=False, server_default=J('[]')), sa.Column('cluster', sa.String(32), nullable=False, server_default=''))
    op.create_index('sec_workload_source', 'sec_workload', ['source'])
    op.create_table('sec_change', sa.Column('id', sa.String(32), primary_key=True), sa.Column('source', sa.String(32), nullable=False),
                    sa.Column('at', when, nullable=False, server_default=sa.text('now()')), sa.Column('policy', sa.String(120), nullable=False, server_default=''),
                    sa.Column('what', sa.LargeBinary(), nullable=False), sa.Column('level', sa.String(5), nullable=False, server_default='info'))
    op.create_index('sec_change_at', 'sec_change', ['at'])


def downgrade() -> None:
    for t in ('sec_change', 'sec_workload', 'sec_member', 'sec_group', 'sec_rule', 'sec_policy', 'sec_source'):
        op.drop_table(t)
