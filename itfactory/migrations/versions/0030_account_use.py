"""2.6h: account.use, what an account opens. The user name alone is no longer unique: the user name with what it opens is.

Revision ID: 0030
Revises: 0029
"""

import sqlalchemy as sa
from alembic import op

revision = "0030"
down_revision = "0029"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("account", sa.Column("use", sa.String(120), nullable=False, server_default=""))
    for x in sa.inspect(op.get_bind()).get_unique_constraints("account"):  # its name depends on the version that made the table
        if x["column_names"] == ["name"]:
            op.drop_constraint(x["name"], "account", type_="unique")
    op.create_unique_constraint("uq_account_name_use", "account", ["name", "use"])


def downgrade() -> None:
    op.drop_constraint("uq_account_name_use", "account", type_="unique")
    op.create_unique_constraint("account_name_key", "account", ["name"])
    op.drop_column("account", "use")
