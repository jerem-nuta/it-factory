"""2.7c: live monitoring (Jerem, 23 December 2026): live_series (the numbers), live_alert (what to look at), live_event (what happened).

Revision ID: 0035
Revises: 0034
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import ARRAY, JSONB

revision = "0035"
down_revision = "0034"
branch_labels = None
depends_on = None


def upgrade() -> None:
    when = lambda name, null=False: sa.Column(name, sa.DateTime(timezone=True), nullable=null)  # noqa: E731
    word = lambda name, n: sa.Column(name, sa.String(n), nullable=False, server_default="")  # noqa: E731
    op.create_table("live_series", sa.Column("obj", sa.String(140), primary_key=True), sa.Column("res", sa.String(1), primary_key=True),
                    sa.Column("start", sa.DateTime(timezone=True), primary_key=True), sa.Column("v", ARRAY(sa.Integer), nullable=False))
    op.create_index("live_series_start", "live_series", ["res", "start"])
    op.create_table(
        "live_alert", sa.Column("id", sa.String(32), primary_key=True), sa.Column("src", sa.String(32), nullable=False), sa.Column("key", sa.String(200), nullable=False),
        sa.Column("by", sa.String(12), nullable=False), sa.Column("kind", sa.String(12), nullable=False), word("cl", 32), word("obj", 140), word("name", 253), word("env", 40),
        sa.Column("sev", sa.String(4), nullable=False), sa.Column("title", sa.String(300), nullable=False), sa.Column("more", sa.Text, nullable=False, server_default=""),
        when("first"), when("last"), when("ended", True), sa.Column("seen_by", sa.LargeBinary, nullable=False), when("seen_at", True),
        sa.Column("meta", JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")))
    op.create_index("live_alert_open", "live_alert", ["src", "key"], unique=True, postgresql_where=sa.text("ended IS NULL"))
    op.create_index("live_alert_when", "live_alert", ["first"])
    op.create_index("live_alert_obj", "live_alert", ["obj"])
    op.create_table(
        "live_event", sa.Column("src", sa.String(32), primary_key=True), sa.Column("ext", sa.String(80), primary_key=True), when("at"), sa.Column("by", sa.String(12), nullable=False),
        sa.Column("what", sa.String(300), nullable=False), sa.Column("more", sa.Text, nullable=False, server_default=""), sa.Column("who", sa.LargeBinary, nullable=False),
        word("name", 253), word("obj", 140), word("cl", 32), word("sev", 4))
    op.create_index("live_event_at", "live_event", ["at"])
    op.create_index("live_event_obj", "live_event", ["obj", "at"])


def downgrade() -> None:
    for t in ("live_event", "live_alert", "live_series"):
        op.drop_table(t)
