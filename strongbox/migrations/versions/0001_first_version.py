"""first version

Revision ID: 0001
Revises: 
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = '0001'
down_revision = None


def upgrade() -> None:
    op.create_table('account',
        sa.Column('id', sa.String(length=32), nullable=False),
        sa.Column('name', sa.String(length=120), nullable=False),
        sa.Column('descr', sa.String(length=300), nullable=False),
        sa.Column('cats', JSONB(), nullable=False),
        sa.Column('restricted', sa.Boolean(), nullable=False),
        sa.Column('pw_mode', sa.String(length=3), nullable=False),
        sa.Column('public_key', sa.Text(), nullable=False),
        sa.Column('secret', sa.LargeBinary(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('name')
    )
    op.create_table('api_call',
        sa.Column('id', sa.String(length=32), nullable=False),
        sa.Column('at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('form', sa.String(length=60), nullable=False),
        sa.Column('env', sa.String(length=60), nullable=False),
        sa.Column('by', sa.String(length=320), nullable=False),
        sa.Column('account', sa.String(length=320), nullable=False),
        sa.Column('status', sa.Integer(), nullable=False),
        sa.Column('result', sa.String(length=200), nullable=False),
        sa.Column('req', sa.Text(), nullable=False),
        sa.Column('resp', sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_table('api_model',
        sa.Column('id', sa.String(length=32), nullable=False),
        sa.Column('name', sa.String(length=60), nullable=False),
        sa.Column('ver', sa.Integer(), nullable=False),
        sa.Column('ops', JSONB(), nullable=False),
        sa.Column('titles', JSONB(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('name')
    )
    op.create_table('audit',
        sa.Column('id', sa.String(length=32), nullable=False),
        sa.Column('at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('who', sa.String(length=320), nullable=False),
        sa.Column('ip', sa.String(length=64), nullable=False),
        sa.Column('action', sa.String(length=80), nullable=False),
        sa.Column('target', sa.String(length=400), nullable=False),
        sa.Column('detail', sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_audit_at'), 'audit', ['at'], unique=False)
    op.create_table('cert_request',
        sa.Column('id', sa.String(length=32), nullable=False),
        sa.Column('who', sa.String(length=320), nullable=False),
        sa.Column('type', sa.String(length=10), nullable=False),
        sa.Column('name', sa.String(length=253), nullable=False),
        sa.Column('aliases', JSONB(), nullable=False),
        sa.Column('ips', JSONB(), nullable=False),
        sa.Column('kind', sa.String(length=10), nullable=False),
        sa.Column('own_key', sa.Boolean(), nullable=False),
        sa.Column('why', sa.String(length=500), nullable=False),
        sa.Column('csr', sa.Text(), nullable=False),
        sa.Column('status', sa.String(length=10), nullable=False),
        sa.Column('reason', sa.String(length=500), nullable=False),
        sa.Column('sent', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_table('certificate',
        sa.Column('id', sa.String(length=32), nullable=False),
        sa.Column('request_id', sa.String(length=32), nullable=True),
        sa.Column('name', sa.String(length=253), nullable=False),
        sa.Column('kind', sa.String(length=10), nullable=False),
        sa.Column('is_root', sa.Boolean(), nullable=False),
        sa.Column('hidden', sa.Boolean(), nullable=False),
        sa.Column('aliases', JSONB(), nullable=False),
        sa.Column('ips', JSONB(), nullable=False),
        sa.Column('pem', sa.Text(), nullable=False),
        sa.Column('expires', sa.DateTime(timezone=True), nullable=False),
        sa.Column('added', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_table('directory',
        sa.Column('id', sa.String(length=32), nullable=False),
        sa.Column('name', sa.String(length=120), nullable=False),
        sa.Column('type', sa.String(length=20), nullable=False),
        sa.Column('on', sa.Boolean(), nullable=False),
        sa.Column('config', JSONB(), nullable=False),
        sa.Column('secret', sa.LargeBinary(), nullable=True),
        sa.Column('created', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('name')
    )
    op.create_table('element',
        sa.Column('id', sa.String(length=32), nullable=False),
        sa.Column('name', sa.String(length=80), nullable=False),
        sa.Column('kind', sa.String(length=40), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('name')
    )
    op.create_table('login_attempt',
        sa.Column('id', sa.String(length=32), nullable=False),
        sa.Column('key', sa.String(length=400), nullable=False),
        sa.Column('at', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_login_attempt_key'), 'login_attempt', ['key'], unique=False)
    op.create_table('person',
        sa.Column('id', sa.String(length=320), nullable=False),
        sa.Column('name', sa.String(length=200), nullable=False),
        sa.Column('dir_id', sa.String(length=32), nullable=False),
        sa.Column('last_seen', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_table('personal_secret',
        sa.Column('id', sa.String(length=32), nullable=False),
        sa.Column('owner', sa.String(length=320), nullable=False),
        sa.Column('name', sa.String(length=120), nullable=False),
        sa.Column('type', sa.String(length=30), nullable=False),
        sa.Column('public', sa.Text(), nullable=False),
        sa.Column('secret', sa.LargeBinary(), nullable=False),
        sa.Column('key_of', sa.String(length=32), nullable=True),
        sa.Column('added', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_personal_secret_owner'), 'personal_secret', ['owner'], unique=False)
    op.create_table('server',
        sa.Column('id', sa.String(length=32), nullable=False),
        sa.Column('f', sa.String(length=253), nullable=False),
        sa.Column('ip', sa.String(length=200), nullable=False),
        sa.Column('env', sa.String(length=40), nullable=False),
        sa.Column('cats', JSONB(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('f')
    )
    op.create_table('session',
        sa.Column('token', sa.String(length=64), nullable=False),
        sa.Column('person', sa.String(length=320), nullable=False),
        sa.Column('name', sa.String(length=200), nullable=False),
        sa.Column('dir_id', sa.String(length=32), nullable=False),
        sa.Column('groups', JSONB(), nullable=False),
        sa.Column('created', sa.DateTime(timezone=True), nullable=False),
        sa.Column('used', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('token')
    )
    op.create_table('setting',
        sa.Column('key', sa.String(length=64), nullable=False),
        sa.Column('value', JSONB(), nullable=False),
        sa.Column('secret', sa.LargeBinary(), nullable=True),
        sa.PrimaryKeyConstraint('key')
    )
    op.create_table('sso_state',
        sa.Column('id', sa.String(length=64), nullable=False),
        sa.Column('dir_id', sa.String(length=32), nullable=False),
        sa.Column('data', JSONB(), nullable=False),
        sa.Column('at', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_table('subnet',
        sa.Column('id', sa.String(length=32), nullable=False),
        sa.Column('name', sa.String(length=40), nullable=False),
        sa.Column('cidr', sa.String(length=18), nullable=False),
        sa.Column('lo', sa.BigInteger(), nullable=False),
        sa.Column('hi', sa.BigInteger(), nullable=False),
        sa.Column('gw', sa.String(length=15), nullable=False),
        sa.Column('vlan', sa.String(length=4), nullable=False),
        sa.Column('who', sa.String(length=5), nullable=False),
        sa.Column('groups', JSONB(), nullable=False),
        sa.Column('person', sa.String(length=320), nullable=False),
        sa.Column('right', sa.String(length=6), nullable=False),
        sa.Column('envs', JSONB(), nullable=False),
        sa.Column('els', JSONB(), nullable=False),
        sa.Column('ranges', JSONB(), nullable=False),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_table('account_password',
        sa.Column('account_id', sa.String(length=32), nullable=False),
        sa.Column('env', sa.String(length=40), nullable=False),
        sa.Column('secret', sa.LargeBinary(), nullable=False),
        sa.Column('changed', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['account_id'], ['account.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('account_id', 'env')
    )
    op.create_table('account_server',
        sa.Column('account_id', sa.String(length=32), nullable=False),
        sa.Column('server_id', sa.String(length=32), nullable=False),
        sa.ForeignKeyConstraint(['account_id'], ['account.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['server_id'], ['server.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('account_id', 'server_id')
    )
    op.create_table('api_environment',
        sa.Column('id', sa.String(length=32), nullable=False),
        sa.Column('model', sa.String(length=32), nullable=False),
        sa.Column('name', sa.String(length=60), nullable=False),
        sa.Column('url', sa.String(length=300), nullable=False),
        sa.Column('login', sa.String(length=10), nullable=False),
        sa.Column('realm', sa.String(length=60), nullable=False),
        sa.Column('shared', sa.Boolean(), nullable=False),
        sa.Column('owner', sa.String(length=320), nullable=False),
        sa.ForeignKeyConstraint(['model'], ['api_model.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_table('api_form',
        sa.Column('id', sa.String(length=32), nullable=False),
        sa.Column('name', sa.String(length=60), nullable=False),
        sa.Column('model', sa.String(length=32), nullable=False),
        sa.Column('op', sa.String(length=300), nullable=False),
        sa.Column('shared', sa.Boolean(), nullable=False),
        sa.Column('owner', sa.String(length=320), nullable=False),
        sa.Column('fields', JSONB(), nullable=False),
        sa.ForeignKeyConstraint(['model'], ['api_model.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_table('group_right',
        sa.Column('dir_id', sa.String(length=32), nullable=False),
        sa.Column('name', sa.String(length=256), nullable=False),
        sa.Column('right', sa.String(length=10), nullable=False),
        sa.ForeignKeyConstraint(['dir_id'], ['directory.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('dir_id', 'name')
    )
    op.create_table('ip_address',
        sa.Column('subnet_id', sa.String(length=32), nullable=False),
        sa.Column('ip', sa.String(length=15), nullable=False),
        sa.Column('host', sa.String(length=63), nullable=False),
        sa.Column('fqdn', sa.String(length=253), nullable=False),
        sa.Column('fn', sa.String(length=60), nullable=False),
        sa.Column('owner', sa.String(length=320), nullable=False),
        sa.ForeignKeyConstraint(['subnet_id'], ['subnet.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('subnet_id', 'ip')
    )


def downgrade() -> None:
    op.drop_table('ip_address')
    op.drop_table('group_right')
    op.drop_table('api_form')
    op.drop_table('api_environment')
    op.drop_table('account_server')
    op.drop_table('account_password')
    op.drop_table('subnet')
    op.drop_table('sso_state')
    op.drop_table('setting')
    op.drop_table('session')
    op.drop_table('server')
    op.drop_index(op.f('ix_personal_secret_owner'), table_name='personal_secret')
    op.drop_table('personal_secret')
    op.drop_table('person')
    op.drop_index(op.f('ix_login_attempt_key'), table_name='login_attempt')
    op.drop_table('login_attempt')
    op.drop_table('element')
    op.drop_table('directory')
    op.drop_table('certificate')
    op.drop_table('cert_request')
    op.drop_index(op.f('ix_audit_at'), table_name='audit')
    op.drop_table('audit')
    op.drop_table('api_model')
    op.drop_table('api_call')
    op.drop_table('account')
