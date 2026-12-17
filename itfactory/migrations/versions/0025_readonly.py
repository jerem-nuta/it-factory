"""2.4b: read-only servers and their asks for keys.

readonly_server: a read-only server added in Deployment and recovery: its name, its address, the public part of its own
identity key (its asks are signed with it), its replication slot, and what it last said (its vault open or not, until when).
readonly_ask: a locked read-only server asks for its keys: its one-time public keys and their fingerprint; a maintenance admin
approves with a fresh phone code, and the answer, both keys sealed to that one-time pair, reaches it through its copy of the
database. Only adds.

Revision ID: 0025
Revises: 0024
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0025"
down_revision = "0024"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table("readonly_server", sa.Column("id", sa.String(32), primary_key=True), sa.Column("name", sa.String(32), nullable=False, unique=True),
                    sa.Column("address", sa.String(45), nullable=False), sa.Column("idpub", sa.String(64), nullable=False, server_default=""),
                    sa.Column("slot", sa.String(63), nullable=False, server_default=""), sa.Column("at", sa.DateTime(timezone=True), nullable=False),
                    sa.Column("by", sa.Text(), nullable=False, server_default=""), sa.Column("meta", JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")))
    op.create_table("readonly_ask", sa.Column("id", sa.String(32), primary_key=True), sa.Column("server", sa.String(32), nullable=False),
                    sa.Column("at", sa.DateTime(timezone=True), nullable=False), sa.Column("pub", JSONB(), nullable=False),
                    sa.Column("fp", sa.String(48), nullable=False), sa.Column("state", sa.String(10), nullable=False, server_default="wait"),
                    sa.Column("answer", JSONB()), sa.Column("by", sa.Text(), nullable=False, server_default=""), sa.Column("done", sa.DateTime(timezone=True)))
    op.create_index("readonly_ask_server", "readonly_ask", ["server", "at"])


def downgrade() -> None:
    op.drop_table("readonly_ask")
    op.drop_table("readonly_server")
