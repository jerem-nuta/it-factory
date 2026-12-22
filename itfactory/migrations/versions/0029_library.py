"""2.6g: the Software library. library_file (what it holds), library_link (links that expire), library_build (builds of a set on a VM). Only adds.

Revision ID: 0029
Revises: 0028
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0029"
down_revision = "0028"
branch_labels = None
depends_on = None


def _t(name: str, null: bool = False) -> sa.Column:
    return sa.Column(name, sa.DateTime(timezone=True), nullable=null)


def _s(name: str, size: int, default: str = "") -> sa.Column:
    return sa.Column(name, sa.String(size), nullable=False, server_default=default)


def upgrade() -> None:
    op.create_table("library_file", sa.Column("id", sa.String(32), primary_key=True), _s("product", 40), _s("version", 60), _s("kind", 30), _s("platform", 40),
                    _s("name", 200), sa.Column("size", sa.BigInteger(), nullable=False, server_default="0"), _s("sha", 64), _s("state", 10, "part"), _s("server", 80),
                    _s("way", 10, "upload"), _s("url", 500), _t("at"), sa.Column("by", sa.Text(), nullable=False, server_default=""), _t("changed"),
                    sa.Column("downloads", sa.Integer(), nullable=False, server_default="0"),
                    sa.Column("meta", JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")))
    op.create_index("library_file_product", "library_file", ["product", "state"])
    op.create_table("library_link", sa.Column("id", sa.String(32), primary_key=True), sa.Column("hash", sa.String(64), nullable=False, unique=True), _s("file", 32),
                    _s("build", 32), _t("until"), sa.Column("by", sa.Text(), nullable=False, server_default=""), _t("at"),
                    sa.Column("used", sa.Integer(), nullable=False, server_default="0"))
    op.create_index("library_link_file", "library_link", ["file"])
    op.create_table("library_build", sa.Column("id", sa.String(32), primary_key=True), _s("kit", 40), _s("system", 20), _s("vm", 253), _s("state", 10, "running"), _t("at"),
                    sa.Column("by", sa.Text(), nullable=False, server_default=""), _t("done", True), _s("task", 32), sa.Column("script", sa.Text(), nullable=False, server_default=""),
                    sa.Column("runbook", sa.Text(), nullable=False, server_default=""), sa.Column("log", sa.Text(), nullable=False, server_default=""),
                    sa.Column("meta", JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")))
    op.create_index("library_build_kit", "library_build", ["kit", "system", "at"])


def downgrade() -> None:
    op.drop_table("library_build")
    op.drop_table("library_link")
    op.drop_table("library_file")
