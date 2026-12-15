"""2.2: Adminbox is now IT Factory.

A database made by Adminbox shows the new name: the setting general.name becomes "IT Factory" where it was still
"Adminbox". A name an admin chose is kept. Nothing else changes.

Revision ID: 0015
Revises: 0014
"""

from alembic import op

revision = '0015'
down_revision = '0014'


def upgrade() -> None:
    op.execute("""UPDATE setting SET value = jsonb_set(value, '{name}', '"IT Factory"') WHERE key = 'general' AND value->>'name' = 'Adminbox'""")


def downgrade() -> None:
    op.execute("""UPDATE setting SET value = jsonb_set(value, '{name}', '"Adminbox"') WHERE key = 'general' AND value->>'name' = 'IT Factory'""")
