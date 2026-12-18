"""2.5a: IT operations.

prism_change: each change IT Factory writes in Prism Central, with its steps, who asked, who approved, the old names and the settings
kept. person.role: what a person was at their last sign-in, to know how many admins can approve. Only adds.

Revision ID: 0027
Revises: 0026
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0027"
down_revision = "0026"
branch_labels = None
depends_on = None


def upgrade() -> None:
    text = lambda name: sa.Column(name, sa.Text(), nullable=False, server_default="")  # noqa: E731
    sealed = lambda name: sa.Column(name, sa.LargeBinary(), nullable=False)  # noqa: E731
    json = lambda name, empty: sa.Column(name, JSONB(), nullable=False, server_default=sa.text(f"'{empty}'::jsonb"))  # noqa: E731
    op.create_table("prism_change", sa.Column("id", sa.String(32), primary_key=True), sa.Column("num", sa.Integer(), nullable=False, unique=True),
                    sa.Column("kind", sa.String(10), nullable=False), sa.Column("title", sa.String(300), nullable=False),
                    sa.Column("place", sa.String(300), nullable=False, server_default=""), json("envs", "[]"), sa.Column("who", sa.Text(), nullable=False),
                    sealed("who_name"), sealed("why"), sa.Column("st", sa.String(9), nullable=False, server_default="wait"),
                    sa.Column("gate", sa.Boolean(), nullable=False, server_default=sa.false()), text("by"), sealed("by_name"),
                    sa.Column("by_at", sa.DateTime(timezone=True)), sealed("reason"), json("steps", "[]"), json("info", "{}"), json("undo", "{}"), json("kept", "[]"),
                    json("pcs", "[]"), sa.Column("demand", sa.String(32), nullable=False, server_default=""),
                    sa.Column("at", sa.DateTime(timezone=True), nullable=False), sa.Column("changed", sa.DateTime(timezone=True), nullable=False))
    op.create_index("ix_prism_change_who", "prism_change", ["who"])
    op.create_index("ix_prism_change_st", "prism_change", ["st"])
    op.add_column("person", sa.Column("role", sa.String(8), nullable=False, server_default=""))


def downgrade() -> None:
    op.drop_column("person", "role")
    op.drop_table("prism_change")
