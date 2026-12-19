"""2.5g: Clean up by owner. cleanup_ask: one question to one owner about what nothing uses, and its answers. Only adds.

Revision ID: 0028
Revises: 0027
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0028"
down_revision = "0027"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table("cleanup_ask", sa.Column("id", sa.String(32), primary_key=True), sa.Column("num", sa.Integer(), nullable=False, unique=True),
                    sa.Column("owner", sa.String(80), nullable=False), sa.Column("owner_name", sa.LargeBinary(), nullable=False),
                    sa.Column("items", JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")), sa.Column("who", sa.Text(), nullable=False),
                    sa.Column("who_name", sa.LargeBinary(), nullable=False), sa.Column("st", sa.String(6), nullable=False, server_default="open"),
                    sa.Column("due", sa.DateTime(timezone=True), nullable=False), sa.Column("reminded", sa.DateTime(timezone=True)),
                    sa.Column("at", sa.DateTime(timezone=True), nullable=False), sa.Column("changed", sa.DateTime(timezone=True), nullable=False))
    op.create_index("ix_cleanup_ask_owner", "cleanup_ask", ["owner"])
    op.create_index("ix_cleanup_ask_who", "cleanup_ask", ["who"])
    op.create_index("ix_cleanup_ask_st", "cleanup_ask", ["st"])


def downgrade() -> None:
    op.drop_table("cleanup_ask")
