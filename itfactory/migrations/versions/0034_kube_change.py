"""2.7b: kube_change (what IT Factory changes in NKP). task.done and task.total become BigInteger: Jerem, 23 December 2026,
19:59, fetched a DVD of more than 2.1 GB, and the count of its bytes did not fit ("DataError").

Revision ID: 0034
Revises: 0033
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0034"
down_revision = "0033"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "kube_change", sa.Column("id", sa.String(32), primary_key=True), sa.Column("num", sa.Integer, nullable=False, unique=True),
        sa.Column("kind", sa.String(10), nullable=False), sa.Column("title", sa.String(300), nullable=False), sa.Column("source", sa.String(32), nullable=False),
        sa.Column("cluster", sa.String(80), nullable=False), sa.Column("env", sa.String(40), nullable=False), sa.Column("who", sa.Text, nullable=False, index=True),
        sa.Column("who_name", sa.LargeBinary, nullable=False), sa.Column("why", sa.LargeBinary, nullable=False), sa.Column("st", sa.String(9), nullable=False, index=True),
        sa.Column("gate", sa.Boolean, nullable=False), sa.Column("by", sa.Text, nullable=False), sa.Column("by_name", sa.LargeBinary, nullable=False), sa.Column("by_at", sa.DateTime(timezone=True)),
        sa.Column("reason", sa.LargeBinary, nullable=False), sa.Column("form", JSONB, nullable=False), sa.Column("steps", JSONB, nullable=False), sa.Column("info", JSONB, nullable=False),
        sa.Column("start", sa.DateTime(timezone=True)), sa.Column("at", sa.DateTime(timezone=True), nullable=False), sa.Column("done", sa.DateTime(timezone=True)))
    op.create_index("kube_change_cluster", "kube_change", ["source", "cluster"])
    for x in ("done", "total"):
        op.alter_column("task", x, type_=sa.BigInteger, existing_type=sa.Integer, existing_nullable=False)
    # Grid Infrastructure is a product of its own (Jerem, 21:21): its installers leave Oracle Database
    op.execute(r"UPDATE library_file SET product = 'oraclegrid' WHERE product = 'oracle' AND (name ~* '^LINUX\.X64_\d+_grid_home\.zip$' OR name = 'V982068-01.zip')")


def downgrade() -> None:
    op.execute("UPDATE library_file SET product = 'oracle' WHERE product = 'oraclegrid'")
    for x in ("done", "total"):
        op.execute(f"UPDATE task SET {x} = 2147483647 WHERE {x} > 2147483647")  # noqa: S608
        op.alter_column("task", x, type_=sa.Integer, existing_type=sa.BigInteger, existing_nullable=False)
    op.drop_table("kube_change")
