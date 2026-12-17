"""2.4c: Clouds, and kubeconfigs in My secrets.

cloud_account: a cloud account, the company's (Administration, Clouds) or a person's own (My clouds): its provider, its ids, regions,
environments, who owns it and who sees it, the console address, the vault accounts or personal secrets that hold its keys, its place on
the map. In 2.4c IT Factory calls no cloud API. subnet.cloud: the cloud account a subnet belongs to. personal_secret.expires: the nearest
expiry of what a secret holds (a kubeconfig's certificates). Only adds.

Revision ID: 0026
Revises: 0025
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0026"
down_revision = "0025"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table("cloud_account", sa.Column("id", sa.String(32), primary_key=True), sa.Column("provider", sa.String(30), nullable=False),
                    sa.Column("name", sa.String(80), nullable=False), sa.Column("ids", JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
                    sa.Column("regions", JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
                    sa.Column("envs", JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
                    sa.Column("owner", sa.Text(), nullable=False, server_default=""), sa.Column("team", sa.String(32), nullable=False, server_default=""),
                    sa.Column("seen", sa.String(10), nullable=False, server_default="all"), sa.Column("console", sa.String(300), nullable=False, server_default=""),
                    sa.Column("vault", JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
                    sa.Column("secrets", JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
                    sa.Column("place", sa.String(32), nullable=False, server_default=""), sa.Column("purpose", sa.String(200), nullable=False, server_default=""),
                    sa.Column("state", sa.String(10), nullable=False, server_default="company"), sa.Column("at", sa.DateTime(timezone=True), nullable=False),
                    sa.Column("by", sa.Text(), nullable=False, server_default=""), sa.Column("changed", sa.DateTime(timezone=True), nullable=False),
                    sa.Column("meta", JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")))
    op.create_index("cloud_account_owner", "cloud_account", ["owner"])
    op.add_column("subnet", sa.Column("cloud", sa.String(32), nullable=False, server_default=""))
    op.add_column("personal_secret", sa.Column("expires", sa.DateTime(timezone=True)))


def downgrade() -> None:
    op.drop_column("personal_secret", "expires")
    op.drop_column("subnet", "cloud")
    op.drop_table("cloud_account")
