"""2.6k: ad_dns and dns_change (the DNS records of Active Directory), project_note (the journal of a project). Only adds.

Revision ID: 0032
Revises: 0031
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0032"
down_revision = "0031"
branch_labels = None
depends_on = None


def _s(name: str, size: int, default: str = "") -> sa.Column:
    return sa.Column(name, sa.String(size), nullable=False, server_default=default)


def _doc(name: str) -> sa.Column:
    return sa.Column(name, JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb"))


def _at(name: str) -> sa.Column:
    return sa.Column(name, sa.DateTime(timezone=True), nullable=False)


def _name(name: str) -> sa.Column:
    return sa.Column(name, sa.Text(), nullable=False, server_default="")


def upgrade() -> None:
    op.create_table("ad_dns", sa.Column("dir_id", sa.String(32), sa.ForeignKey("directory.id", ondelete="CASCADE"), primary_key=True), _at("at"), _doc("doc"))
    op.create_table(
        "dns_change", sa.Column("id", sa.String(32), primary_key=True), sa.Column("num", sa.Integer(), nullable=False, unique=True),
        sa.Column("dir_id", sa.String(32), nullable=False, index=True), sa.Column("kind", sa.String(6), nullable=False), sa.Column("title", sa.String(200), nullable=False),
        sa.Column("why", sa.LargeBinary(), nullable=False), sa.Column("by", sa.Text(), nullable=False), _at("at"), _s("state", 7, "wait"), _name("answered"), _s("note", 300),
        _doc("body"), _doc("doc"))
    op.create_table(
        "project_note", sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("project_id", sa.String(32), sa.ForeignKey("project.id", ondelete="CASCADE"), nullable=False, index=True), _at("at"), sa.Column("by", sa.Text(), nullable=False),
        _s("kind", 7, "done"), sa.Column("text", sa.LargeBinary(), nullable=False), sa.Column("party", sa.LargeBinary(), nullable=False), _s("num", 60),
        sa.Column("url", sa.LargeBinary(), nullable=False), sa.Column("day", sa.Date()), sa.Column("closed", sa.DateTime(timezone=True)), _name("closed_by"))


def downgrade() -> None:
    op.drop_table("project_note")
    op.drop_table("dns_change")
    op.drop_table("ad_dns")
