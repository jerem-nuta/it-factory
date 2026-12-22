"""2.6j: devops_tool (the DevOps tools), app_icon (the icons an admin chooses). Only adds.

Revision ID: 0031
Revises: 0030
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0031"
down_revision = "0030"
branch_labels = None
depends_on = None


def _s(name: str, size: int) -> sa.Column:
    return sa.Column(name, sa.String(size), nullable=False, server_default="")


def upgrade() -> None:
    op.create_table(
        "devops_tool", sa.Column("id", sa.String(32), primary_key=True), _s("key", 20), _s("name", 80), _s("url", 300), _s("about", 300), _s("el", 32), _s("reader", 32), _s("env", 40),
        _s("acc", 32), sa.Column("sso", sa.Boolean(), nullable=False, server_default=sa.text("false")), sa.Column("on", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("groups", JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")), sa.Column("read", JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("at", sa.DateTime(timezone=True), nullable=False), sa.Column("by", sa.Text(), nullable=False, server_default=""))
    op.create_table("app_icon", sa.Column("key", sa.String(40), primary_key=True), sa.Column("data", sa.LargeBinary(), nullable=False), _s("hash", 16), _s("name", 200),
                    sa.Column("by", sa.Text(), nullable=False, server_default=""), sa.Column("changed", sa.DateTime(timezone=True), nullable=False))


def downgrade() -> None:
    op.drop_table("app_icon")
    op.drop_table("devops_tool")
